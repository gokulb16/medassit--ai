"""Run python server.py. One origin serves the booking API, public pages and Streamlit."""

import hmac
import hashlib
import json
from pathlib import Path
import re
import secrets
from threading import Lock
import time
from urllib.parse import parse_qs

from starlette.responses import JSONResponse, Response, FileResponse, RedirectResponse
from starlette.routing import Route, Mount
from starlette.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.applications import Starlette
import streamlit as st
from twilio.request_validator import RequestValidator
from twilio.twiml.messaging_response import MessagingResponse

from portal_config import connected, clinic_ready, whatsapp_ready, db_for, setting
from scheduling import Problem, digest
from appointment_chat import reply

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "portal"
COOKIE = "medica_visit"
HEADERS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}
_lock = Lock()
_counts = {}


def too_fast(request):
    # Secondary local guard. Use a trusted ingress rate limiter on a public deployment.
    identity = request.client.host if request.client else "unknown"
    with _lock:
        minute = int(time.monotonic() // 60)
        if _counts.get("minute") != minute:
            _counts.clear()
            _counts["minute"] = minute
        _counts[identity] = _counts.get(identity, 0) + 1
        return _counts[identity] > 45


def page(request):
    return FileResponse(
        WEB / "index.html",
        headers={
            **HEADERS,
            "Content-Security-Policy": "default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'",
        },
    )


def answer(data, status=200):
    return JSONResponse(data, status_code=status, headers=HEADERS)


def health(request):
    # Liveness only: no patient information, secrets, or external service calls.
    # Successful health checks do not establish clinical readiness.
    return answer({"status": "ok"})


def state(request):
    cookie = request.cookies.get(COOKIE, "")
    fresh = not re.fullmatch("[a-f0-9]{64}", cookie)
    if fresh:
        cookie = secrets.token_hex(32)
    live = connected()
    ready = not live or clinic_ready()
    data = dict(
        demo=not live,
        pilot=live and str(setting("MEDICA_PILOT_DATA_ONLY", "false")).lower() == "true",
        ready=ready,
        slots=[],
        visit=None,
        whatsapp="",
        phone="",
        address="",
        name=setting("CLINIC_NAME") if live else "Medica AI Demo Clinic",
    )
    if ready:
        try:
            db = db_for(cookie)
            with db.transaction() as c:
                data["visit"] = db.current(c, digest(cookie))
                data["slots"] = db.available(c)
            if live:
                data.update(
                    phone=setting("CLINIC_PHONE"),
                    address=setting("CLINIC_ADDRESS"),
                    whatsapp=setting("WHATSAPP_NUMBER") if whatsapp_ready() else "",
                )
        except Exception:
            data["ready"] = False
    r = answer(data)
    if fresh:
        r.set_cookie(
            COOKIE,
            cookie,
            httponly=True,
            secure=live or request.url.scheme == "https",
            samesite="strict",
            max_age=86400 * 31,
        )
    return r


async def body(request, limit):
    chunks = bytearray()
    async for b in request.stream():
        if len(chunks) + len(b) > limit:
            raise Problem("Request too large.")
        chunks.extend(b)
    return chunks.decode("utf-8")


async def modify(request):
    cookie = request.cookies.get(COOKIE, "")
    if (
        not re.fullmatch("[a-f0-9]{64}", cookie)
        or request.headers.get("x-medica") != "booking"
        or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"
        or request.headers.get("content-type", "").split(";")[0] != "application/json"
    ):
        return answer({"error": "Reload the booking page first."}, 403)
    if too_fast(request):
        return answer({"error": "Too many requests. Please try again in a minute."}, 429)
    try:
        data = json.loads(await body(request, 4096))
        if not isinstance(data, dict):
            raise ValueError
        if data.get("action") == "forget":
            r = answer({"cleared": True})
            r.delete_cookie(COOKIE)
            return r
        db = await run_in_threadpool(db_for, cookie)
        if data.get("action") == "practice" and not connected():
            msg = data.get("message", "")
            if not isinstance(msg, str) or len(msg) > 80:
                raise ValueError
            result = await run_in_threadpool(
                reply, db, digest("practice" + cookie), secrets.token_hex(16), msg
            )
            return answer({"reply": result})
        return answer(await run_in_threadpool(db.web, digest(cookie), data))
    except Problem as e:
        return answer({"error": str(e)}, 409)
    except (ValueError, TypeError, UnicodeError):
        return answer({"error": "Check your details."}, 400)
    except Exception:
        return answer({"error": "We could not confirm this request. Refresh before retrying."}, 503)


async def whatsapp(request):
    if not whatsapp_ready():
        return Response(status_code=503)
    if request.headers.get("content-type", "").split(";")[0] != "application/x-www-form-urlencoded":
        return Response(status_code=415)
    try:
        form = parse_qs(await body(request, 65536), keep_blank_values=True, max_num_fields=100)
        if any(len(v) != 1 for v in form.values()):
            return Response(status_code=400)
        fields = {k: v[0] for k, v in form.items()}
        signature = request.headers.get("x-twilio-signature", "")
        valid = RequestValidator(setting("TWILIO_AUTH_TOKEN")).validate(
            setting("WHATSAPP_WEBHOOK_URL"), fields, signature
        )
        if (
            not valid
            or fields.get("To") != "whatsapp:" + setting("WHATSAPP_NUMBER")
            or not re.fullmatch(r"whatsapp:\+[1-9][0-9]{7,14}", fields.get("From", ""))
            or not re.fullmatch(r"(SM|MM)[A-Fa-f0-9]{32}", fields.get("MessageSid", ""))
        ):
            return Response(status_code=403)
        owner = hmac.new(
            setting("BOOKING_PEPPER").encode(), fields["From"].encode(), hashlib.sha256
        ).hexdigest()
    except (ValueError, UnicodeError, Problem, TypeError):
        return Response(status_code=400)
    try:
        db = await run_in_threadpool(db_for, None)
        text = await run_in_threadpool(
            reply, db, owner, fields["MessageSid"], fields.get("Body", "")
        )
        out = MessagingResponse()
        out.message(setting("CLINIC_NAME") + "\n" + text)
        return Response(str(out), media_type="application/xml", headers=HEADERS)
    except Exception:
        return Response(status_code=503)


def to_clinic(request):
    lang = request.query_params.get("lang", "en-IN")
    if lang not in ("en-IN", "hi-IN", "ml-IN", "te-IN", "ta-IN"):
        lang = "en-IN"
    return RedirectResponse(
        "/?clinic="
        + {
            "/patient/check-in": "checkin",
            "/doctor/login": "doctor",
            "/doctor/dashboard": "doctor",
            "/patient/visit": "slip",
            "/find-care": "care",
            "/staff/schedule": "schedule",
        }[request.url.path]
        + "&lang="
        + lang,
        status_code=303,
    )


pages = [
    "/",
    "/how-it-works",
    "/clinics",
    "/about",
    "/privacy",
    "/demo",
    "/book",
    "/appointments",
    "/whatsapp",
    "/help",
]
links = [
    "/patient/check-in",
    "/patient/visit",
    "/doctor/login",
    "/doctor/dashboard",
    "/staff/schedule",
    "/find-care",
]
portal = Starlette(
    routes=[Route(path, page) for path in pages]
    + [Route(path, to_clinic) for path in links]
    + [
        Route("/api/health", health),
        Route("/api/state", state),
        Route("/api/request", modify, methods=["POST"]),
        Route("/webhooks/whatsapp", whatsapp, methods=["POST"]),
        Mount("/assets", app=StaticFiles(directory=WEB)),
    ]
)
clinical = st.App(ROOT / "app.py")


async def app(scope, receive, send):
    path = scope.get("path", "")
    use_portal = scope["type"] == "http" and (
        path in pages + links or path.startswith(("/api/", "/assets/", "/webhooks/"))
    )
    if path == "/" and "clinic" in parse_qs(scope.get("query_string", b"").decode("latin-1")):
        use_portal = False
    await (portal if use_portal else clinical)(scope, receive, send)


if __name__ == "__main__":
    import uvicorn
    import os
    import webbrowser
    from threading import Timer

    port = int(os.getenv("PORT", "8501"))
    if not os.getenv("PORT") and not os.getenv("MEDICA_HEADLESS"):
        Timer(1.5, lambda: webbrowser.open(f"http://localhost:{port}")).start()
    uvicorn.run(app, host=os.getenv("MEDICA_HOST", "127.0.0.1"), port=port, access_log=False)
