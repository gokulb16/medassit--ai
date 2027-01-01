import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from clinic_runtime import DemoClinic, DEMO_PIN, guided_question, manual_brief, draft_payload, translation_matches

class LocalRuntime(unittest.TestCase):
    def test_demo_isolation_and_scoped_update(self):
        a, b = DemoClinic(), DemoClinic()
        row = a.table("consultations").insert({"status": "WAITING", "transcript": ["synthetic"]}).execute().data[0]
        self.assertEqual(b.table("consultations").select("*").execute().data, [])
        with self.assertRaises(ValueError):
            a.table("consultations").update({"status": "COMPLETED"}).execute()
        a.table("consultations").update({"status": "COMPLETED"}).eq("id", row["id"]).execute()
        self.assertEqual(a.table("consultations").select("status").eq("id", row["id"]).execute().data, [{"status": "COMPLETED"}])

    def test_fallback_never_clears_urgency(self):
        t = [{"role":"user","text":"synthetic"}]
        self.assertEqual(manual_brief(t)["urgency_flag"], "UNASSESSED")
        for lang in ("en-IN","ta-IN","hi-IN","te-IN","ml-IN"):
            self.assertTrue(guided_question(t,lang)[0])
            self.assertTrue(guided_question(t*6,lang)[1])

    def test_translation_names_and_missing_instructions(self):
        meds = [{"name": "Example A"}]
        self.assertFalse(translation_matches(meds, {"medicines": [], "follow_up_native": ""}))
        self.assertFalse(translation_matches(meds, {"medicines":[{"medicine_name_english":"Example B","patient_instruction_native":"Demo"}],"follow_up_native":""}))
        self.assertFalse(translation_matches(meds, {"medicines":[{"medicine_name_english":"Example A","patient_instruction_native":" "}],"follow_up_native":""}))
        self.assertTrue(translation_matches(meds, {"medicines":[{"medicine_name_english":"Example A","patient_instruction_native":"Demo"}],"follow_up_native":""}))

class DemoFlow(unittest.TestCase):
    def setUp(self):
        self.at = AppTest.from_file("app.py", default_timeout=12)
        self.at.secrets["MEDICA_LIVE_MODE"] = "false"
        self.at.run()
    def click(self, label):
        next(b for b in self.at.button if b.label.startswith(label)).click().run()
        self.assertFalse(self.at.exception)
    def test_patient_doctor_slip(self):
        with patch("google.genai.Client") as ai, patch("supabase.create_client") as db:
            self.at.text_input[0].input("Example Person")
            self.at.checkbox[0].check().run()
            self.click("Start Check-In")
            self.at.chat_input[0].set_value("Example symptom").run()
            self.assertEqual(len(self.at.chat_message), 3)
            self.click("Finish")
            self.assertIsNotNone(self.at.session_state.slip_id)
            self.at.radio[0].set_value("Doctor").run()
            self.at.text_input[0].input(DEMO_PIN)
            self.click("Unlock")
            self.assertTrue(any("unverified" in x.value for x in self.at.warning))
            next(t for t in self.at.text_area if t.label.startswith("Clinician's")).input("Synthetic clinician note")
            next(t for t in self.at.text_area if t.label.startswith("Follow-up instructions")).input("Demo follow-up").run()
            next(t for t in self.at.text_area if t.label.startswith("Patient-language follow-up")).input("Demo follow-up").run()
            next(t for t in self.at.toggle if t.label == "Set a follow-up date").set_value(True).run()
            self.click("Prepare review")
            self.assertTrue(next(b for b in self.at.button if b.label.startswith("Approve &")).disabled)
            self.at.checkbox[0].check().run()
            self.click("Approve &")
            self.at.radio[0].set_value("My slip").run()
            self.assertFalse(self.at.exception)
            self.assertTrue(any("Synthetic clinician note" in t.value for t in self.at.text))
            self.assertEqual(len(self.at.get("download_button")), 2)
            ai.assert_not_called()
            db.assert_not_called()

    def test_emergency_without_services(self):
        self.at.selectbox[0].set_value("ta-IN").run()
        self.click("Emergency")
        self.assertIn("112", self.at.error[0].value)
        self.at.radio[0].set_value("Find care").run()
        self.assertFalse(self.at.exception)
        self.assertIn("112", self.at.error[0].value)

class FailureFlow(unittest.TestCase):
    def test_live_ai_outage_uses_guided_questions(self):
        import streamlit as st
        st.cache_resource.clear()
        with patch("google.genai.Client") as ai, patch("supabase.create_client"):
            ai.return_value.models.generate_content.side_effect = RuntimeError("test outage")
            at = AppTest.from_file("app.py", default_timeout=12)
            at.secrets.update(dict(MEDICA_LIVE_MODE="true", GEMINI_API_KEY="mock",SUPABASE_URL="mock",SUPABASE_SERVICE_ROLE_KEY="mock", SUPABASE_ANON_KEY="public", MEDICA_STAFF_USER_IDS="0d60eb4b-ffa0-4cf4-b1bc-395e10380ac5"))
            at.run()
            at.checkbox[0].check().run()
            next(b for b in at.button if b.label.startswith("Start Check-In")).click().run()
            at.chat_input[0].set_value("Example symptom").run()
            self.assertFalse(at.exception)
            self.assertTrue(at.session_state.p_guided)
            self.assertEqual(len(at.chat_message), 3)
        st.cache_resource.clear()
