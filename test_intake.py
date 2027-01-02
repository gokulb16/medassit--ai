from unittest import TestCase
from streamlit.testing.v1 import AppTest
from clinic_runtime import guided_question, DEMO_PIN
from build_practice import build, clinic_origin
from intake_prompts import LANGS, TOPICS, SPECIAL


class FollowUp(TestCase):
    def test_prompts_adapt_in_every_language(self):
        for i,lang in enumerate(LANGS):
            for key,terms in TOPICS.items():
                messages=[dict(role="user",text=terms[0]),dict(role="user",text="Yesterday")]
                self.assertEqual(guided_question(messages,lang),(SPECIAL[key][i],False))
        for example in ["காய்ச்சல்","बुखार","జ్వరం","പനി"]:
            self.assertEqual(guided_question([dict(role="user",text=example)]*2,"en-IN")[0],
                             SPECIAL["temperature"][0])

    def test_standalone_includes_intake(self):
        html=build()
        self.assertIn("window.practiceIntake",html)
        self.assertIn("window.intakeCopy",html)
        self.assertIn("Send to demo dashboard",html)
        self.assertNotIn('<script src=',html)
        self.assertNotIn("GEMINI_API_KEY",html)

    def test_optional_connected_clinic_link(self):
        self.assertNotIn("Open connected website", build())
        html = build("https://clinic.example.test/")
        self.assertIn('href="https://clinic.example.test/doctor/login"', html)
        self.assertIn("fictional", html)
        for invalid in ("http://clinic.example", "https://user:secret@clinic.example",
                        "https://clinic.example/path", "https://clinic.example?key=secret",
                        "https://clinic.example:123", "javascript:alert(1)",
                        "https://clinic.example#part", "https://clinic.example\n"):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                clinic_origin(invalid)

    def test_answers_reach_dashboard_once(self):
        at=AppTest.from_file("app.py",default_timeout=15)
        at.secrets["MEDICA_LIVE_MODE"]="false"
        at.run()
        def click(label):
            next(b for b in at.button if b.label.startswith(label)).click().run()
            self.assertFalse(at.exception)
        at.text_input[0].input("Fictional visit")
        at.checkbox[0].check().run()
        click("Start Check-In")
        for text in ("I have a cough","Since yesterday","Dry cough"):
            at.chat_input[0].set_value(text).run()
        self.assertTrue(any("bringing up mucus" in x.value for x in at.text))
        click("Finish")
        at.radio[0].set_value("Doctor").run()
        at.text_input[0].input(DEMO_PIN)
        click("Unlock")
        transcript=at.session_state._demo_db.rows[0]["transcript"]
        self.assertEqual([m["text"] for m in transcript if m["role"]=="user"],
                         ["I have a cough","Since yesterday","Dry cough"])
        self.assertTrue(any("Dry cough" in x.value for x in at.text))
