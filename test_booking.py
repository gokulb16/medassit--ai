"""No external service calls. Each test gets a new fictional clinic."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
import secrets
import xml.etree.ElementTree as ET

from starlette.testclient import TestClient
from twilio.request_validator import RequestValidator
from streamlit.testing.v1 import AppTest

from scheduling import Ledger, Problem
from appointment_chat import reply
from clinic_runtime import DEMO_PIN
import portal_config
import server


class Booking(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "calendar.sqlite3"
        dt = datetime(2030, 1, 1, 8, 0)
        self.clock = self.enterContext(patch("scheduling.now", return_value=dt))
        self.enterContext(patch("appointment_chat.now", self.clock))
        self.db = Ledger(self.path, "clinic")
        self.day = "2030-01-01T"
        self.a, self.b, self.c = [self.day + t for t in ("09:00", "09:30", "10:00")]
        self.db.publish("doctor", self.a, self.c)

    def request(self, owner, action="book", **kwargs):
        return self.db.web(
            owner, dict(action=action, key=secrets.token_hex(16), consent=True, **kwargs)
        )["visit"]

    def send(self, text, sid=None, owner="chat"):
        return reply(self.db, owner, sid or secrets.token_hex(16), text)

    def test_concurrent_competition(self):
        def book(i):
            try:
                return self.request(str(i), at=self.a)
            except Problem:
                return None

        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(bool(v) for v in pool.map(book, range(12))), 1)

    def test_atomic_reschedule_ownership_and_stale_confirmation(self):
        ref = self.request("one", at=self.a)["ref"]
        self.request("two", at=self.b)
        with self.assertRaises(Problem):
            self.request("one", "move", at=self.b, previous=self.a, ref=ref)
        with self.assertRaises(Problem):
            self.request("two", "cancel", ref=ref, previous=self.a)
        self.assertEqual(
            self.request("one", "move", at=self.c, previous=self.a, ref=ref)["ref"], ref
        )
        with self.assertRaises(Problem):
            self.request("one", "cancel", previous=self.a, ref=ref)
        self.assertIsNone(self.request("one", "cancel", previous=self.c, ref=ref))
        self.assertIn(self.c, self.db.board("staff")[1])

    def test_first_consent_and_retry(self):
        req = dict(action="book", at=self.b, key="1234567890abcdef")
        with self.assertRaises(Problem):
            self.db.web("owner", req)
        req["consent"] = True
        self.assertEqual(self.db.web("owner", req), self.db.web("owner", req))
        with self.assertRaises(Problem):
            self.request("owner", at=self.c)
        self.assertEqual(len(self.db.board("staff")[0]), 1)

    def test_staff_time_limits_and_closed_slots(self):
        self.db.staff("doctor", "close", self.b)
        with self.assertRaises(Problem):
            self.request("one", at=self.b)
        for t in ("2029-12-01T09:00", self.day + "09:01", "2030-04-01T09:00"):
            with self.assertRaises(Problem):
                self.db.staff("doctor", "open", t)
        with self.assertRaises(Problem):
            self.db.publish("doctor", self.b, self.a)
        self.assertEqual(self.db.board("doctor")[1], [self.a, self.c])

    def test_desk_and_duplicate_arrival(self):
        ref = self.request("one", at=self.a)["ref"]
        for action, t in (("no-show", self.a), ("arrived", self.c), ("completed", self.a)):
            with self.assertRaises(Problem):
                self.db.staff("staff", action, ref, t)
        self.db.staff("staff", "arrived", ref, self.a)
        with self.assertRaises(Problem):
            self.db.staff("staff", "arrived", ref, self.a)
        self.db.staff("staff", "completed", ref, self.a)
        self.assertEqual(self.db.board("staff")[0][0]["state"], "completed")
        self.assertNotIn(self.a, self.db.board("staff")[1])

    def test_whatsapp_idempotency_and_undo_cancel(self):
        self.assertIn("தமிழ்", self.send("BOOK"))
        self.send("1")
        self.send("1")
        self.assertEqual(self.db.board("desk")[0], [])
        receipt = self.send("yes", "same")
        self.assertIn("Confirmed", receipt)
        self.assertEqual(receipt, self.send("yes", "same"))
        self.send("MOVE")
        self.send("1")
        self.assertIn("09:30", self.send("YES"))
        self.send("CANCEL")
        self.assertIn("09:30", self.send("BACK"))
        self.send("CANCEL")
        self.assertIn("Cancelled", self.send("YES"))
        self.assertEqual(self.db.board("staff")[1], [self.a, self.b, self.c])

    def test_web_beats_chat_confirmation(self):
        for text in ("BOOK", "1", "1"):
            self.send(text)
        self.request("browser", at=self.a)
        self.assertIn("no longer", self.send("YES"))
        self.assertEqual(len(self.db.board("staff")[0]), 1)

    def test_all_chat_languages_and_emergency_abort(self):
        for i, sign in enumerate(
            ("chest pain", "நெஞ்சு வலி", "सीने में दर्द", "ఛాతి నొప్పి", "നെഞ്ചുവേദന"), 1
        ):
            for text in ("LANG", str(i), "1"):
                self.send(text)
            self.assertIn("112", self.send(sign))
            self.send("YES")
        self.assertFalse(self.db.board("doctor")[0])
        with self.db.transaction() as c:
            self.assertNotIn("chest pain", "\n".join(c.iterdump()))

    def test_expiry(self):
        for text in ("BOOK", "1", "1"):
            self.send(text)
        self.clock.return_value += timedelta(minutes=16)
        self.send("YES")
        self.assertFalse(self.db.board("doctor")[0])

    def test_clinic_demo_deduplication(self):
        for _ in range(2):
            self.db.web(
                "x",
                dict(
                    action="demo",
                    key=secrets.token_hex(16),
                    clinic="Example",
                    email="one@example.org",
                    consent=True,
                ),
            )
        leads = self.db.board("staff")[2]
        self.assertEqual(len(leads), 1)
        self.db.staff("staff", "handled", leads[0]["id"])
        self.assertFalse(self.db.board("staff")[2])

    def configure(self):
        cfg = dict(
            MEDICA_LIVE_MODE="true",
            CLINIC_ADDRESS="Fictional",
            CLINIC_NAME="Practice",
            CLINIC_PHONE="+12025550117",
            SUPABASE_URL="example",
            GEMINI_API_KEY="example",
            SUPABASE_SERVICE_ROLE_KEY="example",
            SUPABASE_ANON_KEY="public",
            MEDICA_STAFF_USER_IDS="0d60eb4b-ffa0-4cf4-b1bc-395e10380ac5",
            BOOKING_DB=str(self.path),
            BOOKING_PEPPER="x" * 40,
            TWILIO_AUTH_TOKEN="example-token",
            WHATSAPP_NUMBER="+12025550118",
            WHATSAPP_WEBHOOK_URL="https://example.org/webhooks/whatsapp",
        )
        self.enterContext(patch("portal_config.setting", cfg.get))
        self.enterContext(patch("server.setting", cfg.get))
        self.client = TestClient(server.portal, base_url="https://example.org")
        self.addCleanup(self.client.close)
        return cfg

    def test_real_webhook_path_with_mock_signature(self):
        cfg = self.configure()
        url = cfg["WHATSAPP_WEBHOOK_URL"]
        fields = dict(
            To="whatsapp:" + cfg["WHATSAPP_NUMBER"],
            From="whatsapp:+12025550119",
            Body="BOOK",
            MessageSid="SM" + "a" * 32,
        )
        self.assertEqual(self.client.post(url, data=fields).status_code, 403)

        def signed(text, index):
            fields.update(Body=text, MessageSid="SM" + str(index) * 32)
            signature = RequestValidator(cfg["TWILIO_AUTH_TOKEN"]).compute_signature(url, fields)
            r = self.client.post(url, data=fields, headers={"X-Twilio-Signature": signature})
            if r.status_code != 200:
                return r.status_code
            return ET.fromstring(r.text).findtext("Message")

        for i, text in enumerate(("BOOK", "1", "1", "YES")):
            result = signed(text, i)
        self.assertIn("Confirmed", result)
        self.assertEqual(result, signed("YES", 3))
        fields["To"] = fields["From"]
        self.assertEqual(signed("STATUS", 4), 403)
        self.assertNotIn(self.a, self.client.get("/api/state").json()["slots"])
        with self.db.transaction() as c:
            self.assertNotIn("12025550119", "\n".join(c.iterdump()))

    def test_disabled_live_and_whatsapp(self):
        cfg = self.configure()
        cfg["BOOKING_DB"] = ""
        self.assertFalse(self.client.get("/api/state").json()["ready"])
        self.assertEqual(self.client.post("/webhooks/whatsapp").status_code, 503)
        cfg["MEDICA_LIVE_MODE"] = "false"
        self.assertFalse(portal_config.whatsapp_ready())

    def test_persistent_booking_across_clients_and_reopen(self):
        self.configure()
        first = self.client.get("/api/state").json()
        self.assertIn(self.a, first["slots"])
        self.assertFalse(first["pilot"])
        booking = self.client.post(
            "/api/request",
            json=dict(action="book", at=self.a, consent=True, key=secrets.token_hex(16)),
            headers={"X-Medica": "booking"},
        )
        self.assertEqual(booking.status_code, 200)
        # A distinct device has no owner's cookie; it sees availability, not the visit.
        with TestClient(server.portal, base_url="https://example.org") as other:
            state = other.get("/api/state").json()
            self.assertIsNone(state["visit"])
            self.assertNotIn(self.a, state["slots"])
        # Reopen the on-disk ledger as a new worker would after a restart.
        restored = Ledger(self.path, "clinic")
        self.assertEqual(len(restored.board("staff")[0]), 1)
        self.assertNotIn(self.a, restored.board("staff")[1])

    def test_cookie_access_and_request_checks(self):
        self.configure()
        r = self.client.get("/api/state")
        self.assertIn("HttpOnly", r.headers["set-cookie"])
        self.assertIn("Secure", r.headers["set-cookie"])
        payload = dict(action="book", at=self.a, consent=True, key=secrets.token_hex(16))
        self.assertEqual(self.client.post("/api/request", json=payload).status_code, 403)
        headers = {"X-Medica": "booking"}
        self.assertEqual(
            self.client.post(
                "/api/request", json=payload, headers={**headers, "Sec-Fetch-Site": "cross-site"}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post("/api/request", json=payload, headers=headers).status_code, 200
        )
        self.assertIsNotNone(self.client.get("/api/state").json()["visit"])
        self.client.post("/api/request", json={"action": "forget"}, headers=headers)
        fresh = self.client.get("/api/state").json()
        self.assertIsNone(fresh["visit"])
        self.assertNotIn(self.a, fresh["slots"])
        self.assertEqual(
            self.client.post(
                "/api/request", json={"action": "practice", "message": "BOOK"}, headers=headers
            ).status_code,
            409,
        )

    def test_staff_screen_requires_access(self):
        self.request("x", at=self.b)
        at = AppTest.from_file("app.py", default_timeout=15)
        at.query_params["clinic"] = "schedule"
        at.secrets["MEDICA_LIVE_MODE"] = "false"
        with patch("desk.db_for", return_value=self.db) as mocked:
            at.run()
            self.assertFalse(at.exception)
            mocked.assert_not_called()
            at.text_input[0].input(DEMO_PIN)
            next(b for b in at.button if b.label.startswith("Unlock")).click().run()
            self.assertFalse(at.exception)
            self.assertTrue(mocked.called)
            self.assertTrue(any("09:30" in v.value for v in at.text))
            next(b for b in at.button if b.label.startswith("Lock")).click().run()
            self.assertFalse(at.text)
