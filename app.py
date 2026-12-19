import io
import json
import time
from typing import List, Literal
import streamlit as st
from pydantic import BaseModel
from google import genai
from google.genai import types
from supabase import create_client, Client
from gtts import gTTS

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

GTTS_LANG = {"en-IN": "en", "hi-IN": "hi", "ta-IN": "ta", "te-IN": "te", "ml-IN": "ml"}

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

# --- AI & VOICE FUNCTIONS ---
def run_intake_turn(transcript: list, patient_lang: str, demographics: dict) -> IntakeTurnResponse:
    lang = LANGUAGES[patient_lang]
    system_prompt = f"""
You are Medica AI, a calm General Practice (OPD) pre-consultation intake assistant.
PATIENT PROFILE: Age {demographics.get('age')}, Gender {demographics.get('gender')}, Pregnancy: {demographics.get('pregnancy_status')}.
LANGUAGE LOCK:
- Write 100% of reply_native_script in {lang['name']} ({lang['label']}) native script.
- Accept Romanized/code-switched text if the patient types it, but ALWAYS reply in native script.
- Use simple, polite, everyday spoken phrasing.
CLINICAL RULES:
- Ask ONLY ONE short follow-up question per turn (aim for 5-7 turns total).
- Follow OPQRST + chronic conditions (BP/diabetes), current medications, and drug allergies.
- Clarify Indian idioms: "gas" (acidity vs chest tightness), "body heat" (fever vs burning urination), "giddiness".
- NEVER diagnose or suggest medicines.
- RED FLAGS: Chest pain/pressure, severe breathing trouble, sudden one-sided weakness/slurred speech, heavy bleeding, lip/throat swelling, or self-harm -> set red_flag_detected=True and advise urgent emergency/nurse care in {lang['name']}.
"""
    formatted = "\n".join([f"{m['role'].upper()}: {m['text']}" for m in transcript])
    for attempt in range(3):
        try:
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
        except Exception:
            if attempt < 2:
                time.sleep(2)
            else:
                st.error("The AI server is momentarily busy. Please send your message again.")
                st.stop()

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

def transcribe_audio(audio_bytes: bytes, lang_code: str) -> str:
    lang_name = LANGUAGES[lang_code]["name"]
    res = ai_client.models.generate_content(
        model=MODEL_ID,
        contents=[
            types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav"),
            f"Transcribe this patient's spoken symptoms accurately in {lang_name}. Return ONLY the transcribed text.",
        ],
    )
    return res.text.strip()

def text_to_speech(text: str, lang_code: str) -> bytes:
    tts = gTTS(text=text, lang=GTTS_LANG.get(lang_code, "en"), slow=False)
    buf = io.BytesIO()
    tts.write_to_fp(buf)
    buf.seek(0)
    return buf.read()
def scan_medicine_photo(image_bytes: bytes, mime_type: str) -> str:
    res = ai_client.models.generate_content(
        model=MODEL_ID,
        contents=[
            types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
            "Extract all visible medicine names, strengths (e.g. 500mg), and dosage instructions from this medicine strip or prescription photo. Return a short, clean bulleted list in English. If unreadable, say 'Unable to read clearly.'",
        ],
    )
    return res.text.strip()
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
        for msg in st.session_state.p_messages:
            with st.chat_message("assistant" if msg["role"] == "model" else "user"):
                st.write(msg["text"])

        # Optional: Medicine Strip / Old Prescription Photo Scanner
        with st.expander("📷 Scan Current Medicines or Old Prescription (Optional)"):
            med_photo = st.file_uploader(
                "Upload or take a photo of your tablets / prescription",
                type=["jpg", "jpeg", "png"],
                key=f"photo_{len(st.session_state.p_messages)}",
            )
            if med_photo is not None and st.button("Extract Medicine Names"):
                with st.spinner("Reading medicine photo..."):
                    extracted = scan_medicine_photo(med_photo.getvalue(), med_photo.type)
                st.session_state.p_messages.append({
                    "role": "user",
                    "text": f"[Scanned Medicine Photo]:\n{extracted}",
                })
                st.success("Medicines added to your check-in!")
                st.rerun()

        # Play audio for the latest AI question
        last_msg = st.session_state.p_messages[-1]
        # Play audio for the latest AI question
        last_msg = st.session_state.p_messages[-1]
        if last_msg["role"] == "model":
            if st.button("🔊 Listen to Question"):
                st.audio(text_to_speech(last_msg["text"], st.session_state.p_lang), format="audio/mp3")

        # Voice input (resets automatically after each turn)
        audio_input = st.audio_input(
            "🎤 Tap to speak your symptoms",
            key=f"mic_{len(st.session_state.p_messages)}",
        )
        typed_text = st.chat_input("Or type your symptoms in your selected language...")

        user_text = None
        if audio_input is not None:
            with st.spinner("Listening & transcribing..."):
                user_text = transcribe_audio(audio_input.getvalue(), st.session_state.p_lang)
        elif typed_text:
            user_text = typed_text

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
                try:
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
                except Exception as e:
                    st.error(f"Database error: {e}")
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
        with c2:
            st.markdown("**Chronic Conditions:** " + (", ".join(brief.get("chronic_conditions", [])) or "None"))
            st.markdown("**Current Medications:** " + (", ".join(brief.get("current_medications", [])) or "None"))
            allergies = brief.get("allergies", [])
            if allergies:
                st.warning("**Allergies:** " + ", ".join(allergies))
            else:
                st.markdown("**Allergies:** None reported")

        with st.expander("View Original Transcript & Quotes"):
            for q in brief.get("notable_quotes", []):
                st.markdown(f"> *{q.get('original')}* → {q.get('translated')}")
            st.json(selected.get("transcript", []))

    st.divider()

    # Prescription Builder
    st.subheader("Post-Consultation Prescription & Lab Orders")
    labs = st.multiselect(
        "Recommended Lab Tests",
        ["CBC", "Fasting Blood Sugar", "HbA1c", "Dengue NS1", "Thyroid Profile", "Urine Routine", "ECG", "Chest X-Ray"],
        default=selected.get("lab_tests") or [],
    )

    m1, m2, m3, m4 = st.columns([3, 2, 2, 1])
    med_name = m1.text_input("Medicine Name & Strength (e.g. Paracetamol 500mg)")
    med_sched = m2.selectbox("Schedule", ["1-0-1", "1-1-1", "0-0-1", "1-0-0", "SOS (As needed)"])
    med_timing = m3.selectbox("Meal Timing", ["After food", "Before food", "Anytime"])
    med_days = m4.number_input("Days", min_value=1, max_value=90, value=3)

    # Allergy Guardrail
    patient_allergies = [a.lower() for a in brief.get("allergies", [])]
    if med_name and any(a in med_name.lower() for a in patient_allergies if a and a != "none"):
        st.error(f"⚠️ ALLERGY ALERT: Patient reported allergy matching '{med_name}'!")

    if st.button("+ Add Medicine") and med_name:
        st.session_state.rx_list.append({
            "name": med_name, "schedule": med_sched, "timing": med_timing, "days": med_days
        })

    if st.session_state.rx_list:
        st.table(st.session_state.rx_list)
        if st.button("Clear Medicine List"):
            st.session_state.rx_list = []
            st.rerun()

    follow_up = st.text_input("Follow-up Advice", value="Return in 3 days if symptoms persist.")

    if st.button("Approve, Translate & Save Prescription", type="primary"):
        with st.spinner("Translating prescription into patient's native language..."):
            translated_rx = translate_prescription(st.session_state.rx_list, follow_up, selected["patient_language"])
            final_rx = {
                "medicines_english": st.session_state.rx_list,
                "follow_up_english": follow_up,
                "translated": translated_rx,
                "approved": True,
            }
            supabase.table("consultations").update({
                "lab_tests": labs,
                "prescription": final_rx,
                "status": "COMPLETED",
            }).eq("id", selected["id"]).execute()
            st.session_state.rx_list = []
            st.success("Prescription finalized! Open '3. Patient Take-Home Slip' to view or print.")

# ==========================================
# VIEW 3: DUAL-LANGUAGE TAKE-HOME SLIP
# ==========================================
elif view == "3. Patient Take-Home Slip":
    st.title("Dual-Language Patient Take-Home Slip")
    res = supabase.table("consultations").select("*").eq("status", "COMPLETED").order("created_at", desc=True).limit(20).execute()
    completed = res.data or []
    if not completed:
        st.info("No finalized prescriptions yet. Approve a prescription in the Doctor Dashboard first.")
        st.stop()

    rec = st.selectbox(
        "Select Completed Consultation",
        options=completed,
        format_func=lambda r: f"T-{100 + r['token_number']} | {r['patient_name']} ({LANGUAGES.get(r['patient_language'], {}).get('label', '')})",
    )

    rx = rec.get("prescription") or {}
    translated = rx.get("translated") or {}
    p_lang_label = LANGUAGES.get(rec["patient_language"], {}).get("label", rec["patient_language"])

    st.markdown(f"### 🩺 Medica AI Clinic — Token **T-{100 + rec['token_number']}**")
    st.markdown(f"**Patient:** {rec['patient_name']} | **Language:** {p_lang_label}")

    if rec.get("vitals"):
        v = rec["vitals"]
        st.caption(f"Vitals — BP: {v.get('bp')} | Temp: {v.get('temp')}°F | Pulse: {v.get('pulse')} | SpO₂: {v.get('spo2')}%")

    st.divider()
    st.subheader("Medicines (English for Pharmacist + Native Instructions for Patient)")
    for item in translated.get("medicines", []):
        st.markdown(f"**💊 {item.get('medicine_name_english')}**")
        st.info(item.get("patient_instruction_native"))

    if rec.get("lab_tests"):
        st.subheader("Recommended Lab Tests")
        st.write(", ".join(rec["lab_tests"]))

    st.subheader("Follow-Up Advice")
    st.write(f"**English:** {rx.get('follow_up_english', '')}")
    st.success(f"**{p_lang_label}:** {translated.get('follow_up_native', '')}")

    if st.button("🔊 Listen to Full Prescription Instructions"):
        spoken_parts = [
            f"{m.get('medicine_name_english')}. {m.get('patient_instruction_native')}"
            for m in translated.get("medicines", [])
        ]
        if translated.get("follow_up_native"):
            spoken_parts.append(translated["follow_up_native"])
        full_speech = " . ".join(spoken_parts)
        with st.spinner("Generating audio..."):
            st.audio(text_to_speech(full_speech, rec["patient_language"]), format="audio/mp3")

    st.caption("Tip: Press Ctrl+P (or Share → Print on mobile) to print or save this slip as a PDF.")
    
