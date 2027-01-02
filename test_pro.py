"""Independent regression coverage for Clinic Pro security and follow-up."""
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4
from staff_access import allowed_ids, login, verify, audit, StaffSession
from clinic_services import submit_once, approved_slip_html, calendar_reminder
from clinic_runtime import DemoClinic, DEMO_PIN
from streamlit.testing.v1 import AppTest

ACTOR = "0d60eb4b-ffa0-4cf4-b1bc-395e10380ac5"
OTHER = "c1922b98-6cdf-4968-94ac-4b9f94d76fd1"

class AccessTests(unittest.TestCase):
    def setUp(self):
        self.auth = MagicMock()
        self.user = SimpleNamespace(id=ACTOR, deleted_at=None, banned_until=None)
        self.auth.sign_in_with_password.return_value = SimpleNamespace(
            user=self.user, session=SimpleNamespace(access_token="signature-verified-by-auth"))
        self.auth.get_user.return_value = SimpleNamespace(user=self.user)

    def test_allowlist_fails_closed(self):
        self.assertEqual(allowed_ids(ACTOR + "," + OTHER), {ACTOR,OTHER})
        for value in ("insecure", ACTOR+",garbage", None, 123):
            self.assertFalse(allowed_ids(value))

    def test_sign_in_and_server_verification(self):
        session = login(self.auth,"staff@example.test","secret",{ACTOR})
        self.assertEqual(session.actor_id,ACTOR)
        self.auth.get_user.assert_called_with(session.access_token)
        self.assertFalse(verify(self.auth,session,{OTHER}))
        self.auth.get_user.side_effect=RuntimeError("network failure")
        self.assertFalse(verify(self.auth,session,{ACTOR}))

    def test_denies_wrong_user_and_banned_user(self):
        self.assertIsNone(login(self.auth,"staff@example.test","secret",{OTHER}))
        self.auth.get_user.return_value = SimpleNamespace(user=SimpleNamespace(id=OTHER))
        self.assertFalse(verify(self.auth,StaffSession(ACTOR,"token"),{ACTOR}))
        self.auth.get_user.return_value = SimpleNamespace(user=SimpleNamespace(id=ACTOR,banned_until="future"))
        self.assertFalse(verify(self.auth,StaffSession(ACTOR,"token"),{ACTOR}))

    def test_audit_is_scoped_and_requires_success(self):
        db=MagicMock()
        db.table.return_value.insert.return_value.execute.return_value.data=[{"id":"one"}]
        self.assertTrue(audit(db,ACTOR,"visit_access","visit-1"))
        db.table.return_value.insert.assert_called_once_with({"actor_id":ACTOR,"event_type":"visit_access","consultation_id":"visit-1"})
        self.assertFalse(audit(db,ACTOR,"arbitrary event"))
        db.table.return_value.insert.return_value.execute.side_effect=RuntimeError("db offline")
        self.assertFalse(audit(db,ACTOR,"release_requested","visit-1"))

class PortableTests(unittest.TestCase):
    def test_retry_returns_same_record(self):
        db=DemoClinic(); request=str(uuid4())
        first=submit_once(db,{"status":"WAITING"},request)
        again=submit_once(db,{"status":"WAITING"},request)
        self.assertEqual(first["id"],again["id"])
        self.assertEqual(len(db.rows),1)
        self.assertIsNone(submit_once(db,{},None))

    def test_recover_after_commit_response_loss(self):
        class LostResponseClinic(DemoClinic):
            def table(self,name):
                q=super().table(name)
                insert=q.insert
                def wrapped(payload):
                    original=insert(payload).execute
                    def execute():
                        original()
                        raise TimeoutError("connection interrupted")
                    q.execute=execute
                    return q
                q.insert=wrapped
                return q
        db=LostResponseClinic()
        result=submit_once(db,{"status":"WAITING"},str(uuid4()))
        self.assertEqual(len(db.rows),1)
        self.assertEqual(result["id"],db.rows[0]["id"])

    def test_only_approved_slip_and_escape(self):
        rec={"token_number":1,"patient_name":"<script>alert(1)</script>",
             "prescription":{"approved":True,"clinician_notes":"<img src=x>","medicines_english":[],
             "translated":{"medicines":[],"follow_up_native":"<untrusted>"}}}
        html=approved_slip_html(rec,demo=True)
        self.assertIn("DEMONSTRATION",html)
        self.assertNotIn("<script>",html)
        self.assertIn("&lt;script&gt;",html)
        self.assertIn("&lt;untrusted&gt;",html)
        rec["prescription"]["approved"]=False
        with self.assertRaises(ValueError):
            approved_slip_html(rec)

    def test_calendar_does_not_contain_health_information(self):
        ics=calendar_reminder("2027-01-10")
        self.assertIn("DTSTART;VALUE=DATE:20270110",ics)
        self.assertIn("SUMMARY:Clinic follow-up",ics)
        self.assertNotIn("DESCRIPTION:",ics)

class ProDemo(unittest.TestCase):
    def test_acknowledgement_retains_urgent_flag(self):
        at=AppTest.from_file("app.py", default_timeout=12).run()
        at.checkbox[0].check().run()
        next(b for b in at.button if b.label.startswith("Start Check-In")).click().run()
        at.chat_input[0].set_value("chest pain").run()
        next(b for b in at.button if b.label.startswith("Send urgent")).click().run()
        at.radio[0].set_value("Doctor").run()
        at.text_input[0].input(DEMO_PIN)
        next(b for b in at.button if b.label.startswith("Unlock")).click().run()
        self.assertTrue(any("Immediate staff" in e.value for e in at.error))
        next(b for b in at.button if b.label.startswith("Acknowledge urgent")).click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("Immediate staff" in e.value for e in at.error))
        self.assertTrue(any("acknowledgement" in c.value for c in at.caption))
        self.assertTrue(at.session_state._demo_db.rows[0]["red_flag_detected"])
