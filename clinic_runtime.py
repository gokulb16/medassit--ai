"""Local-first support. Demo records are isolated to the browser's Streamlit session."""
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4
from intake_prompts import LANGS, SPECIAL, topic_for

DEMO_PIN = "73190582"  # Public demo only; never used for real patient access.

@dataclass
class Result:
    data: list

class DemoClinic:
    def __init__(self):
        self.rows = []
        self.next_token = 1

    def table(self, name):
        if name != "consultations":
            raise ValueError("Unknown table")
        return DemoQuery(self)

class DemoQuery:
    def __init__(self, clinic):
        self.clinic = clinic
        self.filters = []
        self.fields = "*"
        self.sort = []
        self.maximum = None
        self.operation = "read"
        self.payload = None

    def select(self, fields):
        self.fields = fields
        return self

    def eq(self, key, value):
        self.filters.append((key, value))
        return self

    def order(self, column, desc=False):
        self.sort.append((column, desc))
        return self

    def limit(self, number):
        self.maximum = number
        return self

    def insert(self, payload):
        self.operation, self.payload = "insert", deepcopy(payload)
        return self

    def update(self, payload):
        self.operation, self.payload = "update", deepcopy(payload)
        return self

    def execute(self):
        if self.operation == "insert":
            nonce = self.payload.get("client_request_id")
            if nonce and any(r.get("client_request_id") == nonce for r in self.clinic.rows):
                raise ValueError("Duplicate request")
            row = dict(self.payload, id=str(uuid4()), token_number=self.clinic.next_token,
                       created_at=datetime.now(timezone.utc).isoformat())
            self.clinic.next_token += 1
            self.clinic.rows.append(row)
            rows = [row]
        else:
            rows = [r for r in self.clinic.rows if all(r.get(k) == v for k, v in self.filters)]
            if self.operation == "update":
                if not self.filters:
                    raise ValueError("Unscoped update")
                for row in rows:
                    row.update(deepcopy(self.payload))
            for key, desc in reversed(self.sort):
                rows.sort(key=lambda r: (r.get(key) is not None, r.get(key)), reverse=desc)
        if self.maximum is not None:
            rows = rows[:self.maximum]
        if self.fields != "*":
            return Result([{k: deepcopy(r.get(k)) for k in self.fields.split(",")} for r in rows])
        return Result(deepcopy(rows))

# Prompts collect facts, not advise on diagnosis or treatment. Native-speaker review is required.
QUESTIONS = {
    "en-IN": ["When did this start?", "How is it affecting you?", "Do you have any ongoing medical conditions?", "What medicines are you taking? Do you have any allergies?", "Anything else you want the doctor to know?"],
    "ta-IN": ["இது எப்போது தொடங்கியது?", "இது உங்களை எப்படிப் பாதிக்கிறது?", "உங்களுக்கு ஏற்கனவே ஏதேனும் நோய்கள் உள்ளனவா?", "என்ன மருந்துகள் எடுத்துக்கொள்கிறீர்கள்? ஏதேனும் ஒவ்வாமை உள்ளதா?", "மருத்துவரிடம் வேறு ஏதாவது சொல்ல விரும்புகிறீர்களா?"],
    "hi-IN": ["यह कब शुरू हुआ?", "इससे आपको क्या परेशानी हो रही है?", "क्या आपको पहले से कोई बीमारी है?", "आप कौन सी दवाएं ले रहे हैं? कोई एलर्जी है?", "डॉक्टर को और कुछ बताना चाहते हैं?"],
    "te-IN": ["ఇది ఎప్పుడు మొదలైంది?", "ఇది మీకు ఎలా ఇబ్బంది కలిగిస్తోంది?", "మీకు ఇప్పటికే ఏవైనా ఆరోగ్య సమస్యలు ఉన్నాయా?", "ఏ మందులు తీసుకుంటున్నారు? ఏమైనా అలర్జీలు ఉన్నాయా?", "వైద్యుడికి ఇంకా ఏమైనా చెప్పాలనుకుంటున్నారా?"],
    "ml-IN": ["ഇത് എപ്പോഴാണ് തുടങ്ങിയത്?", "ഇത് നിങ്ങളെ എങ്ങനെ ബാധിക്കുന്നു?", "നിങ്ങൾക്ക് നേരത്തേ ഏതെങ്കിലും രോഗമുണ്ടോ?", "ഏതൊക്കെ മരുന്നുകൾ കഴിക്കുന്നു? അലർജിയുണ്ടോ?", "ഡോക്ടറോട് മറ്റെന്തെങ്കിലും പറയാനുണ്ടോ?"],
}
READY = {
    "en-IN": "You can send these details to the doctor now. This does not assess how serious your condition is.",
    "ta-IN": "இந்த விவரங்களை இப்போது மருத்துவருக்கு அனுப்பலாம். இது நோயின் தீவிரத்தை மதிப்பிடுவதில்லை.",
    "hi-IN": "अब ये जानकारी डॉक्टर को भेज सकते हैं। इससे बीमारी की गंभीरता का आकलन नहीं होता।",
    "te-IN": "ఈ వివరాలను ఇప్పుడు వైద్యుడికి పంపవచ్చు. ఇది సమస్య తీవ్రతను అంచనా వేయదు.",
    "ml-IN": "ഈ വിവരങ്ങൾ ഇപ്പോൾ ഡോക്ടർക്ക് അയക്കാം. ഇത് രോഗത്തിന്റെ തീവ്രത വിലയിരുത്തുന്നില്ല.",
}

def guided_question(transcript, lang):
    count = sum(m["role"] == "user" for m in transcript)
    questions = QUESTIONS.get(lang, QUESTIONS["en-IN"])
    if count == 2 and lang in LANGS:
        topic = topic_for(" ".join(m["text"] for m in transcript if m["role"] == "user"))
        if topic:
            return SPECIAL[topic][LANGS.index(lang)], False
    if 1 <= count <= len(questions):
        return questions[count - 1], False
    return READY.get(lang, READY["en-IN"]), True

def manual_brief(transcript):
    # An unassessed record must never be labelled routine or cleared by a failed AI call.
    return {"urgency_flag": "UNASSESSED", "manual_review": True, "red_flags": [],
            "patient_statements": [m["text"] for m in transcript if m["role"] == "user"]}

def translation_matches(medicines, translated):
    """Ensure medication names, order and completeness are retained; clinician checks meaning."""
    if not isinstance(translated, dict):
        return False
    items = translated.get("medicines")
    if not isinstance(items, list) or len(items) != len(medicines):
        return False
    return (all(isinstance(t, dict) and t.get("medicine_name_english") == m.get("name")
               and isinstance(t.get("patient_instruction_native"), str)
               and t["patient_instruction_native"].strip()
               for m, t in zip(medicines, items))
            and isinstance(translated.get("follow_up_native"), str))

def draft_payload(medicines, advice, translated, labs, notes):
    if not translation_matches(medicines, translated):
        raise ValueError("Translation does not match medicine list")
    return deepcopy({"medicines_english": medicines, "follow_up_english": advice,
                      "translated": translated, "lab_tests": labs, "clinician_notes": notes})

def sanitized_input(value, limit=2000):
    return str(value or "").strip()[:limit]
