"""Synthetic cross-device workflow and public liveness tests — no live patient data."""
import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

import streamlit as st
from streamlit.testing.v1 import AppTest
from starlette.testclient import TestClient
from clinic_runtime import DemoClinic, Result
import server

STAFF = "0d60eb4b-ffa0-4cf4-b1bc-395e10380ac5"
SETTINGS = dict(
    MEDICA_LIVE_MODE="true", GEMINI_API_KEY="test-ai", SUPABASE_URL="https://fiction.invalid",
    SUPABASE_SERVICE_ROLE_KEY="server-only-test", SUPABASE_ANON_KEY="public-test",
    MEDICA_STAFF_USER_IDS=STAFF, MEDICA_PILOT_DATA_ONLY="true",
)

class SharedDatabase(DemoClinic):
    """Test double for one remote store, including the audit insert operation."""
    def __init__(self):
        super().__init__()
        self.events = []
        self.accessed_tables = []

    def table(self, name):
        self.accessed_tables.append(name)
        if name == "medica_pilot_audit_events":
            def insert(event):
                self.events.append(event)
                return SimpleNamespace(execute=lambda: Result([event]))
            return SimpleNamespace(insert=insert)
        if name != "medica_pilot_consultations":
            raise AssertionError("Pilot attempted to access a non-pilot table")
        return super().table("consultations")

class ConnectedSessions(TestCase):
    def setUp(self):
        st.cache_resource.clear()
        self.addCleanup(st.cache_resource.clear)
        self.db = SharedDatabase()
        self.auth = MagicMock()
        staff = SimpleNamespace(id=STAFF, deleted_at=None, banned_until=None)
        self.auth.sign_in_with_password.return_value = SimpleNamespace(
            user=staff, session=SimpleNamespace(access_token="test-staff-token"))
        self.auth.get_user.return_value = SimpleNamespace(user=staff)
        client = SimpleNamespace(auth=self.auth)
        self.enterContext(patch("supabase.create_client",
                                side_effect=lambda url, key, **kwargs: client if key == SETTINGS["SUPABASE_ANON_KEY"] else self.db))
        self.ai_factory = self.enterContext(patch("google.genai.Client"))
        self.ai = self.ai_factory.return_value.models.generate_content

    def session(self, view="checkin", **override):
        at = AppTest.from_file("app.py", default_timeout=15)
        at.secrets.update(dict(SETTINGS, **override))
        at.query_params["clinic"] = view
        at.run()
        self.assertFalse(at.exception)
        return at

    def click(self, at, prefix):
        next(b for b in at.button if b.label.startswith(prefix)).click().run()
        self.assertFalse(at.exception)

    def report(self, name, symptom, ai=False):
        p = self.session()
        p.text_input[0].input(name)
        if not ai and not p.toggle[0].disabled:
            p.toggle[0].set_value(True)
        p.checkbox[0].check().run()
        self.click(p, "Start Check-In")
        if ai:
            self.ai.return_value.text = json.dumps({
                "reply_native_script": "When did the ankle discomfort begin?",
                "red_flag_detected": False, "intake_complete": False})
        p.chat_input[0].set_value(symptom).run()
        self.assertFalse(p.exception)
        if ai:
            self.assertEqual(len(p.chat_message), 3)
            self.ai.return_value.text = json.dumps({
                "urgency_flag": "ROUTINE", "patient_demographics_line": "Synthetic",
                "chief_complaint": symptom, "hpi_bullets": [symptom],
                "pertinent_negatives": [], "chronic_conditions": [], "current_medications": [],
                "allergies": [], "red_flags": [], "notable_quotes": []})
        self.click(p, "Finish")
        self.assertTrue(any("recorded" in item.value for item in p.success))
        return p

    def sign_in(self, doctor):
        doctor.text_input[0].input("doctor@example.test")
        doctor.text_input[1].input("fictional-password")
        self.click(doctor, "Unlock Dashboard")

    def test_two_patients_and_separate_doctor_queue(self):
        doctor = self.session("doctor")
        self.assertFalse(self.db.events)
        self.assertFalse(doctor.selectbox)
        p = self.report("Fictional patient A", "Example ankle discomfort", ai=True)
        self.assertEqual(len(self.db.rows), 1)
        self.assertEqual(self.db.rows[0]["clinical_summary"]["chief_complaint"], "Example ankle discomfort")
        self.assertIsNotNone(p.session_state.slip_id)
        self.assertFalse(doctor.selectbox)
        self.sign_in(doctor)
        self.assertEqual(doctor.selectbox[0].value["patient_name"], "Fictional patient A")
        st.cache_resource.clear()
        other = self.report("Fictional patient B", "Example itchy skin")
        self.assertNotEqual(p.session_state.slip_id, other.session_state.slip_id)
        self.click(doctor, "Refresh queue")
        self.assertEqual(len(doctor.selectbox[0].options), 2)
        self.assertTrue(any("Fictional patient B" in choice for choice in doctor.selectbox[0].options))
        self.assertEqual(len(self.db.rows), 2)
        self.assertEqual(set(self.db.accessed_tables), {"medica_pilot_consultations", "medica_pilot_audit_events"})
        self.assertTrue(any(e["event_type"] == "visit_access" for e in self.db.events))
        stranger = self.session("doctor")
        self.assertFalse(stranger.selectbox)
        self.auth.get_user.side_effect = RuntimeError("Revoked")
        doctor.run()
        self.assertFalse(doctor.selectbox)

    def test_ai_init_failure_keeps_shared_records_accessible(self):
        self.ai_factory.side_effect = RuntimeError("AI outage")
        self.report("Fictional patient", "Example symptom")
        doctor = self.session("doctor")
        self.sign_in(doctor)
        self.assertEqual(doctor.selectbox[0].value["patient_name"], "Fictional patient")

    def test_missing_ai_key_keeps_guided_intake_enabled(self):
        at = self.session(GEMINI_API_KEY="")
        self.assertTrue(at.toggle[0].disabled)
        self.assertTrue(at.toggle[0].value)
        at.checkbox[0].check().run()
        self.click(at, "Start Check-In")
        at.chat_input[0].set_value("Fictional symptom").run()
        self.click(at, "Finish")
        self.assertEqual(len(self.db.rows), 1)
        self.ai_factory.assert_not_called()

    def test_incomplete_connected_config_never_exposes_demo_pin(self):
        for view in ("checkin", "doctor"):
            at = self.session(view, SUPABASE_SERVICE_ROLE_KEY="")
            self.assertTrue(any("Configuration is incomplete" in e.value for e in at.error))
            self.assertFalse(at.text_input)
            self.assertFalse(at.checkbox)
        self.assertFalse(self.db.rows)

    def test_public_health_is_not_a_data_api(self):
        with TestClient(server.portal) as client:
            r = client.get("/api/health")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json(), {"status": "ok"})
            self.assertEqual(r.headers["cache-control"], "no-store")
            self.assertFalse(r.cookies)
