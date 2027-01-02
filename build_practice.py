"""Build a self-contained walkthrough from the same frontend as the booking portal."""
from base64 import b64encode
from html import escape
from urllib.parse import urlsplit
import argparse
import re
from pathlib import Path
import json
from intake_prompts import INTRO, LANGS, TOPICS, SPECIAL
from clinic_runtime import QUESTIONS
from safeguards import ALERT, SIGNS

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "portal"


def practice_code():
    bank={}
    example=["I have a fever since yesterday.","நேற்று முதல் காய்ச்சல் உள்ளது.","मुझे कल से बुखार है।","నిన్నటి నుంచి జ్వరం ఉంది.","ഇന്നലെ മുതൽ പനി ഉണ്ട്."]
    for i,lang in enumerate(LANGS):
        item=dict(zip(["start","impact","history","medicines","other"],QUESTIONS[lang]))
        item.update({key:items[i] for key,items in SPECIAL.items()})
        bank[lang]=dict(item,concern=INTRO[i],alert=ALERT[lang],example=example[i])
    copy=json.dumps(dict(bank=bank,signs=SIGNS,topics=TOPICS),ensure_ascii=False)
    return "window.intakeCopy = "+copy+";\n"+(ROOT/"practice_intake.js").read_text(encoding="utf-8")+"\n"+(ROOT/"practice.js").read_text(encoding="utf-8")


def clinic_origin(url):
    """Only a verified, explicitly supplied HTTPS origin is eligible for a public link."""
    if not isinstance(url, str) or re.search(r"\s", url):
        raise ValueError("Supply an HTTPS origin without whitespace.")
    u = urlsplit(url)
    if (u.scheme != "https" or not u.hostname or u.username or u.password or
            u.port is not None or u.path not in ("", "/") or u.query or u.fragment or
            not re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9.\-]*[a-zA-Z0-9])?", u.netloc) or
            "." not in u.hostname):
        raise ValueError("Supply the verified clinic HTTPS origin without a path, port or credentials.")
    return "https://" + u.netloc


def build(clinic_url=None):
    html = (WEB / "index.html").read_text(encoding="utf-8")
    html = html.replace('<link rel="preload" href="/assets/consultation.webp" as="image">', '')
    css = (WEB / "app.css").read_text(encoding="utf-8")
    html = html.replace('<link rel="stylesheet" href="/assets/app.css">', f'<style>{css}</style>')
    for marker, path in [('<!-- PREVIEW -->', ROOT / "practice.js"),
                         ('<script src="/assets/app.js"></script>', WEB / "app.js")]:
        script = practice_code() if path.name == "practice.js" else path.read_text(encoding="utf-8")
        assert "</script>" not in script.lower() and marker in html
        html = html.replace(marker, f'<script>{script}</script>')
    image = b64encode((WEB / "consultation.webp").read_bytes()).decode("ascii")
    html = html.replace("/assets/consultation.webp", "data:image/webp;base64," + image)
    if clinic_url:
        origin = escape(clinic_origin(clinic_url), quote=True)
        link = ('<div class="wrap note" role="region" aria-label="Connected clinic">'
                '<strong>Connected clinic test site</strong> — the walkthrough below is fictional. '
                f'<a href="{origin}/" target="_blank" rel="noopener noreferrer">Open connected website</a> · '
                f'<a href="{origin}/doctor/login" target="_blank" rel="noopener noreferrer">Staff sign-in</a></div>')
        html = html.replace('<main id="main"', link + '<main id="main"', 1)
    return html


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clinic-url", help="Verified hosted HTTPS origin, never a guessed address")
    parser.add_argument("--output", type=Path, default=ROOT / "Open-Practice.html")
    args = parser.parse_args()
    result = build(args.clinic_url)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(result, encoding="utf-8")
