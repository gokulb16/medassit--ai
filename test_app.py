import json
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

from safeguards import ALERT, escalated, valid_pin, warning_sign


class Safeguards(unittest.TestCase):
    def test_signs(self):
        for phrase in ("CHEST-PAIN", "I can’t breathe", "heavy bleeding", "slurred speech",
                       "swollen lips", "hurt myself", "நெஞ்சு வலி", "सीने में दर्द",
                       "nenju vali", "ఛాతిలో నొప్పి", "നെഞ്ചുവേദന"):
            with self.subTest(phrase=phrase):
                self.assertTrue(warning_sign(phrase))
        self.assertFalse(warning_sign("My ankle hurts"))

    def test_pin(self):
        for pin in (None, "", 12345678, "1234", "12345678", "00000000", "not valid"):
            self.assertFalse(valid_pin(pin))
        self.assertTrue(valid_pin("03741582"))

    def test_priority(self):
        self.assertTrue(escalated(True, {"urgency_flag": "ROUTINE"}))
        self.assertTrue(escalated(False, {"urgency_flag": "EMERGENCY"}))
        self.assertTrue(escalated(False, {"red_flags": ["concern"]}))
        self.assertFalse(escalated(False, {"urgency_flag": "ROUTINE"}))


class App(unittest.TestCase):
    def setUp(self):
        st.cache_resource.clear()
        self.addCleanup(st.cache_resource.clear)
        self.factory = self.enterContext(patch("supabase.create_client"))
        self.db = self.factory.return_value
        auth_client = MagicMock()
        self.auth = auth_client.auth
        self.actor_id = "0d60eb4b-ffa0-4cf4-b1bc-395e10380ac5"
        user = SimpleNamespace(id=self.actor_id, deleted_at=None, banned_until=None)
        self.auth.sign_in_with_password.return_value = SimpleNamespace(user=user, session=SimpleNamespace(access_token="test-jwt"))
        self.auth.get_user.return_value = SimpleNamespace(user=user)
        self.factory.side_effect = lambda url, key, **kwargs: auth_client if key == "public" else self.db
        self.audit = self.enterContext(patch("staff_access.audit", return_value=True))

        self.ai = self.enterContext(patch("google.genai.Client")).return_value.models.generate_content
        self.at = AppTest.from_file("app.py", default_timeout=10)
        self.at.secrets.update(dict(GEMINI_API_KEY="mock", SUPABASE_URL="mock",
                                    SUPABASE_SERVICE_ROLE_KEY="mock", SUPABASE_ANON_KEY="public", MEDICA_STAFF_USER_IDS=self.actor_id, MEDICA_LIVE_MODE="true"))
        self.at.run()

    def tearDown(self):
        self.assertFalse(self.at.exception)

    def click(self, label):
        next(b for b in self.at.button if b.label.startswith(label)).click().run()

    def start(self):
        self.at.checkbox[0].check().run()
        self.click("Start Check-In")
        self.assertEqual(len(self.at.chat_message), 1)

    def reply(self, flag):
        self.ai.return_value.text = json.dumps(dict(reply_native_script="Next question",
                                                    red_flag_detected=flag))
        self.at.chat_input[0].set_value("Ankle hurts").run()

    def test_chat_once(self):
        self.start()
        self.reply(False)
        self.assertEqual(len(self.at.chat_message), 3)

    def test_local_without_ai(self):
        self.start()
        self.at.chat_input[0].set_value("chest pain").run()
        self.ai.assert_not_called()
        self.assertFalse(self.at.chat_input)
        self.assertIn("112", self.at.error[0].value)
        insert = self.db.table.return_value.insert
        insert.return_value.execute.return_value.data = [dict(id=7, token_number=1)]
        self.click("Send urgent")
        self.assertTrue(insert.call_args.args[0]["red_flag_detected"])
        self.assertFalse(self.at.info)
        self.assertIn("112", self.at.error[0].value)
        self.ai.assert_not_called()
        self.click("New Patient")
        self.assertIsNone(self.at.session_state.slip_id)

    def test_ai_only(self):
        self.start()
        self.reply(True)
        self.assertFalse(self.at.chat_input)
        self.assertIn("112", self.at.error[0].value)

    def test_manual(self):
        self.at.selectbox[0].set_value("ta-IN").run()
        self.click("Emergency")
        self.assertEqual(self.at.error[0].value, ALERT["ta-IN"])
        self.ai.assert_not_called()

    def test_locked(self):
        self.at.secrets["MEDICA_STAFF_USER_IDS"] = ""
        for view in self.at.radio[0].options[1:3]:
            self.at.radio[0].set_value(view).run()
            self.assertIn("disabled", self.at.error[0].value)
        self.db.table.assert_not_called()

    def test_slip_filter(self):
        self.at.session_state.slip_id = 7
        query = self.db.table.return_value.select.return_value.eq.return_value
        query.eq.return_value.order.return_value.limit.return_value.execute.return_value.data = []
        self.at.radio[0].set_value(self.at.radio[0].options[2]).run()
        query.eq.assert_called_once_with("id", 7)

    def test_staff_lock(self):
        self.at.radio[0].set_value("Doctor").run()
        response = self.auth.sign_in_with_password.return_value
        self.auth.sign_in_with_password.side_effect = RuntimeError("bad login")
        self.at.text_input[0].input("staff@example.test")
        self.at.text_input[1].input("wrong")
        self.click("Unlock")
        self.db.table.assert_not_called()
        self.auth.sign_in_with_password.side_effect = None
        self.auth.sign_in_with_password.return_value = response
        self.db.table.return_value.select.return_value.eq.return_value.order.return_value.order.return_value.limit.return_value.execute.return_value.data = []
        self.at.text_input[0].input("staff@example.test")
        self.at.text_input[1].input("test")
        self.click("Unlock")
        self.db.table.assert_called_once_with("consultations")
        self.click("Lock staff")
        self.assertEqual(self.at.session_state.doctor_until, 0)
        self.assertIsNone(self.at.session_state.staff_session)

    def test_summary_only(self):
        self.start()
        self.reply(False)
        brief = dict(urgency_flag="EMERGENCY", patient_demographics_line="",
                     chief_complaint="Test", hpi_bullets=[], pertinent_negatives=[],
                     chronic_conditions=[], current_medications=[], allergies=[],
                     red_flags=[], notable_quotes=[])
        self.ai.return_value.text = json.dumps(brief)
        self.click("Finish")
        self.assertIn("112", self.at.error[0].value)
        self.db.table.assert_not_called()
        self.assertEqual(self.at.session_state.pending_brief, brief)

    def test_interrupted_intake_dashboard(self):
        self.at.radio[0].set_value(self.at.radio[0].options[1]).run()
        rows = self.db.table.return_value.select.return_value.eq.return_value.order.return_value.order.return_value.limit.return_value.execute.return_value
        rows.data = [dict(id=7, patient_name="Example", patient_language="en-IN",
                          token_number=1, status="WAITING", red_flag_detected=True,
                          clinical_summary={"urgency_flag": "EMERGENCY"}, transcript=[])]
        self.db.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = rows.data
        self.at.text_input[0].input("staff@example.test")
        self.at.text_input[1].input("test")
        self.click("Unlock")
        self.assertIn("Immediate staff", self.at.error[0].value)
        self.assertIn("unverified", self.at.warning[0].value)
        self.assertEqual(self.at.text_input[0].value, "")

    def test_failed_attempts(self):
        self.at.radio[0].set_value(self.at.radio[0].options[1]).run()
        self.auth.sign_in_with_password.side_effect = RuntimeError("invalid")
        for _ in range(5):
            self.at.text_input[0].input("staff@example.test")
            self.at.text_input[1].input("1234")
            self.click("Unlock")
        self.at.run()
        self.assertTrue(self.at.warning)
        self.assertFalse(self.at.text_input)
        self.db.table.assert_not_called()

    def test_audit_failure_prevents_staff_read(self):
        self.audit.return_value = False
        self.at.radio[0].set_value("Doctor").run()
        self.at.text_input[0].input("staff@example.test")
        self.at.text_input[1].input("test")
        self.click("Unlock")
        self.db.table.assert_not_called()
        self.assertEqual(self.at.session_state.doctor_until, 0)

    def test_staff_revoked_after_login(self):
        self.at.radio[0].set_value("Doctor").run()
        self.db.table.return_value.select.return_value.eq.return_value.order.return_value.order.return_value.limit.return_value.execute.return_value.data = []
        self.at.text_input[0].input("staff@example.test")
        self.at.text_input[1].input("test")
        self.click("Unlock")
        self.db.reset_mock()
        self.auth.get_user.side_effect = RuntimeError("Auth unavailable")
        self.at.run()
        self.assertIsNone(self.at.session_state.staff_session)
        self.assertEqual(self.at.session_state.doctor_until, 0)
        self.db.table.assert_not_called()

    def test_uncertain_submission_freezes_payload(self):
        self.start()
        self.reply(False)
        self.at.session_state.p_guided = True
        insert = self.db.table.return_value.insert
        insert.return_value.execute.return_value.data = []
        self.db.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = []
        self.click("Finish")
        self.assertFalse(self.at.chat_input)
        self.assertTrue(self.at.session_state.p_pending_payload)
        self.assertTrue(next(b for b in self.at.button if b.label.startswith("Reset Intake")).disabled)
        original = insert.call_args.args[0]
        insert.return_value.execute.return_value.data = [dict(id=7,token_number=1)]
        self.click("Retry same")
        self.assertEqual(original,insert.call_args.args[0])
        self.assertEqual(self.at.session_state.slip_id,7)

    def test_auto_reply_audio(self):
        tts = self.enterContext(patch("gtts.gTTS"))
        tts.return_value.write_to_fp.side_effect = lambda stream: stream.write(b"mock")
        self.at.selectbox[0].set_value("ta-IN").run()
        self.start()
        tts.assert_not_called()
        self.at.toggle[0].set_value(True).run()
        self.assertTrue(self.at.get("audio")[0].proto.autoplay)
        self.reply(False)
        self.assertEqual(tts.call_args.kwargs["lang"], "ta")
        self.assertEqual(tts.call_args.kwargs["text"], "Next question")
        self.assertTrue(self.at.get("audio")[0].proto.autoplay)
        self.at.run()
        self.assertFalse(self.at.get("audio")[0].proto.autoplay)
        self.assertEqual(tts.call_count, 2)
        self.click("Reset Intake")
        self.assertNotIn("clip", self.at.session_state)

    def test_manual_audio_retry(self):
        tts = self.enterContext(patch("gtts.gTTS"))
        self.start()
        tts.return_value.write_to_fp.side_effect = RuntimeError("offline")
        self.click("🔊 Listen to reply")
        self.assertTrue(self.at.warning)
        self.assertTrue(self.at.chat_input)
        tts.return_value.write_to_fp.side_effect = lambda stream: stream.write(b"mock")
        self.click("Retry audio")
        self.assertTrue(self.at.get("audio"))
        self.assertFalse(self.at.warning)
