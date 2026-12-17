import json
from typing import List, Literal
import streamlit as st
from pydantic import BaseModel
from google import genai
from google.genai import types
from supabase import create_client, Client

st.set_page_config(page_title="Medica AI", page_icon="🩺", layout="wide")

# --- CONFIG & SECRETS ---
GEMINI_API_KEY = st.secrets.get("GEMINI_API_KEY", "")
SUPABASE_URL = st.secrets.get("SUPABASE_URL", "")
SUPABASE_KEY = st.secrets.get("SUPABASE_SERVICE_ROLE_KEY", "")
DOCTOR_PIN = str(st.secrets.get("DOCTOR_PIN", "1234"))
MODEL_ID = st.secrets.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

if not GEMINI_API_KEY or not SUPABASE_URL or not SUPABASE_KEY:
    st.error("Missing API keys! Add GEMINI_API_KEY, SUPABASE_URL, and SUPABASE_SERVICE_ROLE_KEY in Streamlit Secrets.")
    st.stop()

@st.cache_resource
def get_clients():
    ai_client = genai.Client(api_key=GEMINI_API_KEY)
    db_client: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
    return ai_client, db_client

ai_client, supabase = get_clients()

LANGUAGES = {
    "en-IN": {"name": "English", "label": "English", "greeting": "Hello. Please tell me what health problem you are experiencing today."},
    "hi-IN": {"name": "Hindi", "label": "हिन्दी (Hindi)", "greeting": "नमस्ते। कृपया बताइए कि आपको क्या स्वास्थ्य समस्या है।"},
    "ta-IN": {"name": "Tamil", "label": "தமிழ் (Tamil)", "greeting": "வணக்கம். உங்களுக்கு என்ன உடல்நலப் பிரச்சனை என்பதைச் சொல்லுங்கள்."},
    "te-IN": {"name": "Telugu", "label": "తెలుగు (Telugu)", "greeting": "నమస్కారం. మీకు ఎలాంటి ఆరోగ్య సమస్య ఉందో చెప్పండి."},
    "ml-IN": {"name": "Malayalam", "label": "മലയാളം (Malayalam)", "greeting": "നമസ്കാരം. നിങ്ങൾക്ക് എന്താണ് ആരോഗ്യപ്രശ്നം എന്ന് പറയാമോ?"},
}

# --- PYDANTIC SCHEMAS ---
class IntakeTurnResponse(BaseModel):
    reply_native_script: str
    red_flag_detected: bool
    red_flag_reason: str = ""
    intake_complete: bool = False

class PatientQuote(BaseModel):
    original: str
    translated: str

class DoctorClinicalBrief(BaseModel):
    urgency_flag: Literal["ROUTINE", "URGENT", "EMERGENCY"]
    patient_demographics_line: str
    chief_complaint: str
    hpi_bullets: List[str]
    pertinent_negatives: List[str]
    chronic_conditions: List[str]
    current_medications: List[str]
    allergies: List[str]
    red_flags: List[str]
    notable_quotes: List[PatientQuote]

class TranslatedMedicine(BaseModel):
    medicine_name_english: str
    patient_instruction_native: str

class TranslatedPrescription(BaseModel):
    medicines: List[TranslatedMedicine]
    follow_up_native: str

# --- AI FUNCTIONS ---
def run_intake_turn(transcript: list, patient_lang: str, demographics: dict) -> IntakeTurnResponse:
    lang = LANGUAGES[patient_lang]
    system_prompt = f"""
You are Medica AI, a calm General Practice (OPD) pre-consultation intake assistant.
PATIENT PROFILE: Age {demographics.get('age')}, Gender {demographics.get('gender')}, Pregnancy: {demographics.get('pregnancy_status')}.
LANGUAGE LOCK:
- Write 100% of reply_native_script in {lang['name']} ({lang['label']}) native script.
- Accept Romanized/code-switched text (Tanglish, Manglish, Hinglish, Tenglish), but ALWAYS reply in native script.
- Use simple, polite, everyday spoken phrasing.
CLINICAL RULES:
- Ask ONLY ONE short follow-up question per turn (aim for 5-7 turns total).
- Follow OPQRST + chronic conditions (BP/diabetes), current medications, and drug allergies.
- Clarify Indian idioms: "gas" (acidity vs chest tightness), "body heat" (fever vs burning urination), "giddiness".
- NEVER diagnose or suggest medicines.
- RED FLAGS: Chest pain/pressure, severe breathing trouble, sudden one-sided weakness/slurred speech, heavy bleeding, lip/throat swelling, or self-harm -> set red_flag_detected=True and advise urgent emergency/nurse care in {lang['name']}.
"""
    formatted = "\n".join([f"{m['role'].upper()}: {m['text']}" for m in transcript])
    res = ai_client.models.generate_content(
        model=MODEL_ID,
        contents=formatted,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            response_mime_type="application/json",
            response_schema=IntakeTurnResponse,
            temperature=0.2,
        ),
    )
    return IntakeTurnResponse.model_validate_json(res.text)

def generate_doctor_brief(transcript: list, patient_lang: str, doctor_lang: str, demographics: dict) -> dict:
    p_lang = LANGUAGES[patient_lang]["name"]
    d_lang = LANGUAGES[doctor_lang]["name"]
    prompt = f"""
Convert this General Practice patient intake transcript (originally in {p_lang}) into a scannable 15-second clinical brief in {d_lang}.
Do NOT invent facts not stated by the patient.
Demographics: {json.dumps(demographics)}
Transcript: {json.dumps(transcript, ensure_ascii=False)}
"""
    res = ai_client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=DoctorClinicalBrief,
            temperature=0.1,
        ),
    )
    return DoctorClinicalBrief.model_validate_json(res.text).model_dump()

def translate_prescription(medicines: list, follow_up: str, patient_lang: str) -> dict:
    lang = LANGUAGES[patient_lang]
    prompt = f"""
Translate these prescription instructions into simple, clear spoken {lang['name']} ({lang['label']} native script).
Keep medicine names in English unchanged; translate ONLY dosage schedule, meal timing, duration, and follow-up advice.
Medicines: {json.dumps(medicines)}
Follow-up: "{follow_up}"
"""
    res = ai_client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=TranslatedPrescription,
            temperature=0.1,
        ),
    )
    return TranslatedPrescription.model_validate_json(res.text).model_dump()

# --- SESSION STATE ---
for key, default in [
    ("p_step", "setup"),
    ("p_lang", "en-IN"),
    ("p_messages", []),
    ("p_red_flag", False),
    ("p_token", None),
    ("p_demo", {}),
    ("p_name", ""),
    ("p_phone", ""),
    ("doc_unlocked", False),
    ("rx_list", []),
]:
    if key not in st.session_state:
        st.session_state[key] = default

# --- NAVIGATION ---
st.sidebar.title("🩺 Medica AI")
view = st.sidebar.radio("Switch View", ["1. Patient Check-In", "2. Doctor Dashboard", "3. Patient Take-Home Slip"])

# ==========================================
# VIEW 1: PATIENT CHECK-IN
# ==========================================
if view == "1. Patient Check-In":
    st.title("Patient Pre-Consultation Check-In")

    if st.session_state.p_step == "setup":
        lang_code = st.selectbox(
            "Select Your Language / भाषा / மொழி / భాష / ഭാഷ",
            options=list(LANGUAGES.keys()),
            format_func=lambda k: LANGUAGES[k]["label"],
        )
        col1, col2 = st.columns(2)
        p_name = col1.text_input("Patient Name (Optional)")
        p_phone = col2.text_input("Phone Number (Optional)")

        col3, col4, col5 = st.columns(3)
        age = col3.number_input("Age", min_value=0, max_value=120, value=30)
        gender = col4.selectbox("Gender", ["Female", "Male", "Other"])
        preg = col5.selectbox(
            "Pregnancy / Breastfeeding",
            ["Not applicable", "No", "Yes", "Unknown"] if gender == "Female" else ["Not applicable"],
        )
        consent = st.checkbox("I consent to share my health symptoms with the clinic doctor for consultation preparation.")

        if st.button("Start Check-In", type="primary", disabled=not consent):
            st.session_state.p_lang = lang_code
            st.session_state.p_name = p_name or "Walk-in Patient"
            st.session_state.p_phone = p_phone
            st.session_state.p_demo = {"age": age, "gender": gender, "pregnancy_status": preg}
            st.session_state.p_messages = [{"role": "model", "text": LANGUAGES[lang_code]["greeting"]}]
            st.session_state.p_red_flag = False
            st.session_state.p_step = "chat"
            st.rerun()

    elif st.session_state.p_step == "chat":
        st.caption(f"Active Language: **{LANGUAGES[st.session_state.p_lang]['label']}**")
        if st.session_state.p_red_flag:
            st.error("🚨 Urgent symptom detected! Please alert the clinic nurse or seek emergency care immediately.")

        for msg in st.session_state.p_messages:
            with st.chat_message("assistant" if msg["role"] == "model" else "user"):
                st.write(msg["text"])

        user_text = st.chat_input("Type your symptoms in your language (or Tanglish/Manglish/Hinglish)...")
        if user_text:
            st.session_state.p_messages.append({"role": "user", "text": user_text})
            with st.spinner("Analyzing..."):
                reply = run_intake_turn(st.session_state.p_messages, st.session_state.p_lang, st.session_state.p_demo)
            if reply.red_flag_detected:
                st.session_state.p_red_flag = True
            st.session_state.p_messages.append({"role": "model", "text": reply.reply_native_script})
            st.rerun()

        st.divider()
        col_a, col_b = st.columns([1, 1])
        if col_a.button("Finish & Send to Doctor", type="primary", disabled=len(st.session_state.p_messages) < 3):
            with st.spinner("Generating structured clinical brief & saving..."):
                summary = generate_doctor_brief(
                    st.session_state.p_messages, st.session_state.p_lang, "en-IN", st.session_state.p_demo
                )
                inserted = supabase.table("consultations").insert({
                    "patient_name": st.session_state.p_name,
                    "patient_phone": st.session_state.p_phone or None,
                    "demographics": st.session_state.p_demo,
                    "patient_language": st.session_state.p_lang,
                    "doctor_language": "en-IN",
                    "consent_given": True,
                    "status": "WAITING",
                    "red_flag_detected": st.session_state.p_red_flag,
                    "transcript": st.session_state.p_messages,
                    "clinical_summary": summary,
                }).execute()
                row = inserted.data[0]
                st.session_state.p_token = f"T-{100 + row['token_number']}"
                st.session_state.p_step = "done"
                st.rerun()
        if col_b.button("Reset Intake"):
            st.session_state.p_step = "setup"
            st.rerun()

    elif st.session_state.p_step == "done":
        st.success("✅ Your details have been sent to the doctor!")
        st.metric("Your Clinic Token Number", st.session_state.p_token)
        st.info("Please wait in the lounge until your token number is called.")
        if st.button("New Patient Check-In"):
            st.session_state.p_step = "setup"
            st.rerun()

# ==========================================
# VIEW 2: DOCTOR DASHBOARD
# ==========================================
elif view == "2. Doctor Dashboard":
    st.title("Doctor Dashboard")

    if not st.session_state.doc_unlocked:
        pin = st.text_input("Enter Doctor PIN (Default: 1234)", type="password")
        if st.button("Unlock Dashboard", type="primary"):
            if pin == DOCTOR_PIN:
                st.session_state.doc_unlocked = True
                st.rerun()
            else:
                st.error("Incorrect PIN.")
        st.stop()

    res = supabase.table("consultations").select("*").order("created_at", desc=True).limit(30).execute()
    records = res.data or []
    if not records:
        st.info("No patient records yet. Complete a check-in in View 1 first.")
        st.stop()

    selected = st.selectbox(
        "Select Patient from Queue",
        options=records,
        format_func=lambda r: f"T-{100 + r['token_number']} | {r['patient_name']} | {r['status']} | {LANGUAGES.get(r['patient_language'], {}).get('name', r['patient_language'])}",
    )

    # Nurse Vitals Strip
    st.subheader("Nurse Vitals Strip")
    v = selected.get("vitals") or {}
    vc1, vc2, vc3, vc4, vc5 = st.columns(5)
    bp = vc1.text_input("BP (mmHg)", value=v.get("bp", "120/80"))
    temp = vc2.text_input("Temp (°F)", value=v.get("temp", "98.6"))
    pulse = vc3.text_input("Pulse (bpm)", value=v.get("pulse", "78"))
    spo2 = vc4.text_input("SpO₂ (%)", value=v.get("spo2", "99"))
    weight = vc5.text_input("Weight (kg)", value=v.get("weight", ""))
    if st.button("Save Vitals"):
        supabase.table("consultations").update({
            "vitals": {"bp": bp, "temp": temp, "pulse": pulse, "spo2": spo2, "weight": weight}
        }).eq("id", selected["id"]).execute()
        st.success("Vitals saved.")

    st.divider()

    # Clinical Brief + Re-Translate
    col_l, col_r = st.columns([3, 1])
    col_l.subheader("15-Second Structured Clinical Brief")
    doc_lang = col_r.selectbox(
        "Doctor Language",
        options=list(LANGUAGES.keys()),
        index=list(LANGUAGES.keys()).index(selected.get("doctor_language", "en-IN")),
        format_func=lambda k: LANGUAGES[k]["name"],
    )
    if col_r.button("Re-Translate Brief"):
        with st.spinner("Translating brief..."):
            new_brief = generate_doctor_brief(
                selected["transcript"], selected["patient_language"], doc_lang, selected.get("demographics") or {}
            )
            supabase.table("consultations").update({
                "doctor_language": doc_lang, "clinical_summary": new_brief
            }).eq("id", selected["id"]).execute()
            st.rerun()

    brief = selected.get("clinical_summary") or {}
    if brief:
        urgency = brief.get("urgency_flag", "ROUTINE")
        if urgency == "EMERGENCY" or selected.get("red_flag_detected"):
            st.error(f"🚨 URGENCY: {urgency} — Red Flags: {', '.join(brief.get('red_flags', []))}")
        else:
            st.info(f"**Urgency:** {urgency} | **Demographics:** {brief.get('patient_demographics_line', '')}")

        st.markdown(f"### Chief Complaint: {brief.get('chief_complaint', '')}")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**History of Present Illness (HPI):**")
            for b in brief.get("hpi_bullets", []):
                st.markdown(f"- {b}")
            st.markdown("**Pertinent Negatives:** " + (", ".join(brief.get("pertinent_negatives", [])) or "None"))
