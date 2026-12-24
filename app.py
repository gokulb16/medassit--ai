import hmac
import io
import ui
from safeguards import ALERT, escalated, valid_pin, warning_sign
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
DOCTOR_PIN = st.secrets.get("DOCTOR_PIN")
MODEL_ID = st.secrets.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

if not GEMINI_API_KEY or not SUPABASE_URL or not SUPABASE_KEY:
    st.error("Missing API keys! Add GEMINI_API_KEY, SUPABASE_URL, and SUPABASE_SERVICE_ROLE_KEY in Streamlit Secrets.")
    st.error(ALERT["en-IN"])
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
    tts = gTTS(text=text, lang=GTTS_LANG.get(lang_code, "en"), slow=False, timeout=(3, 8))
    buf = io.BytesIO()
    tts.write_to_fp(buf)
    buf.seek(0)
    return buf.read()


def play_speech(text, lang, scope, label, automatic=False):
    # Keep only one clip in this session. Never share speech across patients.
    key = (scope, lang, text)
    if st.session_state.get("clip_key") != key:
        st.session_state.clip_key = key
        st.session_state.clip = None
        st.session_state.clip_failed = False

    failed = st.session_state.clip_failed
    start = False
    if st.session_state.clip is None:
        if (automatic and not failed) or st.button("Retry audio" if failed else label):
            try:
                with st.spinner("Preparing audio..."):
                    audio = text_to_speech(text, lang)
                    if not audio:
                        raise ValueError("Empty response")
                st.session_state.clip = audio
                st.session_state.clip_failed = False
                start = True
            except Exception:
                st.session_state.clip_failed = True
                if not failed:
                    st.rerun()
        if st.session_state.clip_failed:
            st.warning("Audio unavailable. Read the text above or retry audio.")
    if st.session_state.clip:
        st.audio(st.session_state.clip, format="audio/mpeg", autoplay=start)
        st.caption("If you hear nothing, press ▶ on the player.")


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
    ("pending_brief", None),
    ("p_token", None),
    ("p_demo", {}),
    ("p_name", ""),
    ("p_phone", ""),
    ("doctor_until", 0),
    ("failures", 0),
    ("blocked_until", 0),
    ("slip_id", None),
    ("rx_list", []),
]:
    if key not in st.session_state:
        st.session_state[key] = default

def lock_staff():
    if st.session_state.doctor_until:
        st.session_state.pop("clip", None)
        st.session_state.pop("clip_key", None)
        st.session_state.pop("clip_failed", None)
    st.session_state.doctor_until = 0
    st.session_state.rx_list = []
    st.session_state.pop("rx_patient", None)


def staff_active():
    return valid_pin(DOCTOR_PIN) and time.monotonic() < st.session_state.doctor_until


def require_staff():
    if staff_active():
        return
    lock_staff()
    if not valid_pin(DOCTOR_PIN):
        st.error("Staff access disabled. Configure a random 8–16 digit DOCTOR_PIN string in Secrets.")
        st.stop()
    if time.monotonic() < st.session_state.blocked_until:
        st.warning("Too many attempts. Try again in one minute.")
        st.stop()
    with st.form("staff", clear_on_submit=True):
        st.subheader("Staff sign-in")
        st.caption("Enter your clinic PIN to access patient records.")
        pin = st.text_input("Enter Doctor PIN", type="password", max_chars=16)
        if st.form_submit_button("Unlock Dashboard", type="primary", use_container_width=True):
            if hmac.compare_digest(pin.encode(), DOCTOR_PIN.encode()):
                st.session_state.doctor_until = time.monotonic() + 900
                st.session_state.failures = 0
                st.rerun()
            st.session_state.failures += 1
            if st.session_state.failures >= 5:
                st.session_state.blocked_until = time.monotonic() + 60
                st.session_state.failures = 0
            st.error("Access denied.")
    st.stop()


def reset_patient():
    for key in ("clip", "clip_key", "clip_failed", "read_replies", "p_name", "p_phone", "p_demo", "p_token", "p_messages",
                "p_red_flag", "pending_brief", "slip_id", "p_step", "p_lang"):
        st.session_state.pop(key, None)
    st.rerun()


# --- NAVIGATION ---
view = ui.navigation()

if view == "Check-in":
    lock_staff()
elif staff_active() and st.button("Lock staff access"):
    lock_staff()
    st.rerun()

if st.session_state.slip_id is not None and st.button("End patient session"):
    reset_patient()

# ==========================================
# VIEW 1: PATIENT CHECK-IN
# ==========================================
if view == "Check-in":
    step = st.session_state.p_step
    if step == "setup":
        ui.banner("Patient check-in", "Welcome to Medica AI", "Tell us a little about yourself before you meet your doctor.")
        ui.progress(1)
        with st.container(key="panel_details"):
            title, help_area = st.columns([2, 1], vertical_alignment="center")
            title.subheader("Your details")
            with help_area:
                help_now = st.button("Emergency / Help now", key="help", icon=":material/emergency:", use_container_width=True)
            lang_code = st.selectbox(
                "Preferred language  /  भाषा  /  மொழி  /  భాష  /  ഭാഷ",
                options=list(LANGUAGES.keys()),
                format_func=lambda k: LANGUAGES[k]["label"],
            )
            if help_now:
                st.session_state.p_lang = lang_code
                st.session_state.p_step = "help"
                st.rerun()
            col1, col2 = st.columns(2)
            p_name = col1.text_input("Name (optional)", placeholder="Your full name")
            p_phone = col2.text_input("Phone (optional)", placeholder="Your phone number")
            col3, col4, col5 = st.columns(3)
            age = col3.number_input("Age", min_value=0, max_value=120, value=30)
            gender = col4.selectbox("Gender", ["Female", "Male", "Other"])
            preg = col5.selectbox(
                "Pregnancy or breastfeeding",
                ["Not applicable", "No", "Yes", "Unknown"] if gender == "Female" else ["Not applicable"],
            )
            consent = st.checkbox(
                "I agree to share my check-in with the clinic and store it in Supabase. "
                "Gemini processes symptoms, profile, recordings and uploaded photos. "
                "Google text-to-speech processes text I choose to hear."
            )
            start = st.button("Start Check-In", type="primary", disabled=not consent,
                              use_container_width=True, icon=":material/arrow_forward:")
        if start:
            st.session_state.p_lang = lang_code
            st.session_state.p_name = p_name or "Walk-in Patient"
            st.session_state.p_phone = p_phone
            st.session_state.p_demo = {"age": age, "gender": gender, "pregnancy_status": preg}
            st.session_state.p_messages = [{"role": "model", "text": LANGUAGES[lang_code]["greeting"]}]
            st.session_state.pending_brief = None
            st.session_state.p_red_flag = False
            st.session_state.p_step = "chat"
            st.rerun()

    elif st.session_state.p_step == "help":
        st.error(ALERT[st.session_state.p_lang])
        if st.button("Reset Intake"):
            reset_patient()

    elif st.session_state.p_step == "chat":
        ui.progress(2)
        st.subheader("Tell us how you feel")
        st.caption(f"Active Language: **{LANGUAGES[st.session_state.p_lang]['label']}**")
        if st.session_state.p_red_flag:
            st.error(ALERT[st.session_state.p_lang])
            play_speech(ALERT[st.session_state.p_lang], st.session_state.p_lang,
                        "alert", "🔊 Listen to alert", st.session_state.get("read_replies", False))
        elif st.button("Emergency / Help now", key="help", icon=":material/emergency:"):
            st.session_state.p_red_flag = True
            st.rerun()

        for msg in st.session_state.p_messages:
            with st.chat_message("assistant" if msg["role"] == "model" else "user"):
                st.write(msg["text"])


        if not st.session_state.p_red_flag:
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


            automatic = st.toggle(
                "Read replies aloud", key="read_replies",
                help="Send each new assistant reply to Google text-to-speech for playback."
            )
            index = max(i for i, msg in enumerate(st.session_state.p_messages) if msg["role"] == "model")
            play_speech(st.session_state.p_messages[index]["text"], st.session_state.p_lang,
                        ("reply", index), "🔊 Listen to reply", automatic)

            # Voice input (resets automatically after each turn)
            audio_input = st.audio_input(
                "🎤 Tap to speak your symptoms",
                key=f"mic_{len(st.session_state.p_messages)}",
            )
            typed_text = st.chat_input("Or type your symptoms in your selected language...")

            user_text = None
            if audio_input is not None:
                with st.spinner("Listening & transcribing..."):
                    try:
                        user_text = transcribe_audio(audio_input.getvalue(), st.session_state.p_lang)
                    except Exception:
                        st.error("Recording could not be processed. Type your symptoms or alert staff now.")
            elif typed_text:
                user_text = typed_text

            if user_text:
                st.session_state.p_messages.append({"role": "user", "text": user_text})
                if warning_sign(user_text):
                    st.session_state.p_red_flag = True
                    st.rerun()
                with st.spinner("Analyzing..."):
                    reply = run_intake_turn(st.session_state.p_messages, st.session_state.p_lang, st.session_state.p_demo)
                if reply.red_flag_detected:
                    st.session_state.p_red_flag = True
                else:
                    st.session_state.p_messages.append({"role": "model", "text": reply.reply_native_script})
                st.rerun()

        st.divider()
        col_a, col_b = st.columns([1, 1])
        flagged = st.session_state.p_red_flag
        label = "Send urgent note to doctor (optional)" if flagged else "Finish & Send to Doctor"
        if col_a.button(label, type="primary", disabled=len(st.session_state.p_messages) < (2 if flagged else 3)):
            with st.spinner("Preparing check-in..."):
                if flagged:
                    summary = st.session_state.pending_brief or {
                        "urgency_flag": "EMERGENCY", "red_flags": ["Immediate staff review required"]
                    }
                else:
                    try:
                        summary = generate_doctor_brief(
                            st.session_state.p_messages, st.session_state.p_lang, "en-IN", st.session_state.p_demo
                        )
                    except Exception:
                        st.error("Could not prepare a summary. Please speak to clinic staff.")
                        st.stop()
                    if escalated(False, summary):
                        st.session_state.pending_brief = summary
                        st.session_state.p_red_flag = True
                        st.rerun()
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
                    }).select("id,token_number").execute()
                    row = inserted.data[0]
                    st.session_state.slip_id = row["id"]
                    st.session_state.p_token = f"T-{100 + row['token_number']}"
                    st.session_state.p_step = "done"
                    st.rerun()
                except Exception:
                    st.error("Could not confirm check-in. Please contact clinic staff.")
        if col_b.button("Reset Intake"):
            reset_patient()

    elif st.session_state.p_step == "done":
        ui.progress(3)
        st.success("Your details have been sent to the doctor!")
        st.metric("Your Clinic Token Number", st.session_state.p_token)
        if st.session_state.p_red_flag:
            st.error(ALERT[st.session_state.p_lang])
        else:
            st.info("Please wait in the lounge until your token number is called.")
        if st.button("New Patient Check-In"):
            reset_patient()

# ==========================================
# VIEW 2: DOCTOR DASHBOARD
# ==========================================
elif view == "Doctor":
    ui.banner("Clinical workspace", "Doctor dashboard", "Review patient histories, record vitals and prepare prescriptions.")

    require_staff()
    columns = "id,token_number,patient_name,status,patient_language,doctor_language,vitals,clinical_summary,transcript,demographics,red_flag_detected,lab_tests"
    res = (supabase.table("consultations").select(columns)
           .order("created_at", desc=True).limit(30).execute())
    records = res.data or []
    records.sort(key=lambda r: not escalated(r.get("red_flag_detected"), r.get("clinical_summary") or {}))
    if not records:
        st.info("No patients have checked in yet.")
        st.stop()

    selected = st.selectbox(
        "Select Patient from Queue",
        options=records,
        format_func=lambda r: ("🚨 " if escalated(r.get("red_flag_detected"), r.get("clinical_summary") or {}) else "") +
            f"T-{100 + r['token_number']} | {r['patient_name']} | {r['status']} | {LANGUAGES.get(r['patient_language'], {}).get('name', r['patient_language'])}",
    )
    if st.session_state.get("rx_patient") != selected["id"]:
        st.session_state.rx_patient = selected["id"]
        st.session_state.rx_list = []

    # Vital signs
    with st.container(key="panel_vitals"):
        st.subheader("Vital signs")
        v = selected.get("vitals") or {}
        vc1, vc2, vc3, vc4, vc5 = st.columns(5)
        bp = vc1.text_input("BP (mmHg)", value=v.get("bp", ""))
        temp = vc2.text_input("Temp (°F)", value=v.get("temp", ""))
        pulse = vc3.text_input("Pulse (bpm)", value=v.get("pulse", ""))
        spo2 = vc4.text_input("SpO₂ (%)", value=v.get("spo2", ""))
        weight = vc5.text_input("Weight (kg)", value=v.get("weight", ""))
        if st.button("Save Vitals"):
            supabase.table("consultations").update({
                "vitals": {"bp": bp, "temp": temp, "pulse": pulse, "spo2": spo2, "weight": weight}
            }).eq("id", selected["id"]).execute()
            st.success("Vitals saved.")


    with st.container(key="panel_summary"):
        # Clinical Brief + Re-Translate
        col_l, col_r = st.columns([3, 1])
        col_l.subheader("Clinical summary")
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
                    "doctor_language": doc_lang, "clinical_summary": new_brief,
                    "red_flag_detected": escalated(selected.get("red_flag_detected"), new_brief)
                        or escalated(False, selected.get("clinical_summary") or {}),
                }).eq("id", selected["id"]).execute()
                st.rerun()

        brief = selected.get("clinical_summary") or {}
        if escalated(selected.get("red_flag_detected"), brief):
            st.error("🚨 Immediate staff review required. " + ", ".join(brief.get("red_flags", [])))
        if brief and "chief_complaint" not in brief:
            st.warning("Intake interrupted. History and allergies are unverified. Review the transcript with the patient.")
            st.json(selected.get("transcript", []))
        elif brief:
            urgency = brief.get("urgency_flag", "ROUTINE")
            if not escalated(selected.get("red_flag_detected"), brief):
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
    with st.container(key="panel_orders"):
        st.subheader("Prescription and lab orders")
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
                st.success("Prescription finalized! Open 'Take-home slip' to view or print.")


# ==========================================
# VIEW 3: DUAL-LANGUAGE TAKE-HOME SLIP
# ==========================================
elif view == "My slip":
    ui.banner("After your visit", "Take-home slip", "Review your medicines, tests and follow-up instructions.")
    own_id = st.session_state.slip_id
    if own_id is None:
        require_staff()
    query = supabase.table("consultations").select(
        "token_number,patient_name,patient_language,prescription,vitals,lab_tests"
    ).eq("status", "COMPLETED")
    if not staff_active():
        query = query.eq("id", own_id)
    res = query.order("created_at", desc=True).limit(20).execute()
    completed = res.data or []
    if not completed:
        st.info("No slip is available yet. Check again after the doctor approves your prescription.")
        st.stop()

    rec = st.selectbox(
        "Select Completed Consultation",
        options=completed,
        format_func=lambda r: f"T-{100 + r['token_number']} | {r['patient_name']} ({LANGUAGES.get(r['patient_language'], {}).get('label', '')})",
    )

    rx = rec.get("prescription") or {}
    translated = rx.get("translated") or {}
    p_lang_label = LANGUAGES.get(rec["patient_language"], {}).get("label", rec["patient_language"])

    with st.container(key="panel_slip"):
        st.markdown(f"### Medica AI  ·  Token **T-{100 + rec['token_number']}**")
        st.markdown(f"**Patient:** {rec['patient_name']} | **Language:** {p_lang_label}")

        if rec.get("vitals"):
            v = rec["vitals"]
            st.caption(f"Vitals — BP: {v.get('bp')} | Temp: {v.get('temp')}°F | Pulse: {v.get('pulse')} | SpO₂: {v.get('spo2')}%")

        st.divider()
        st.subheader("Medicines and instructions")
        for item in translated.get("medicines", []):
            st.markdown(f"**{item.get('medicine_name_english')}**")
            st.info(item.get("patient_instruction_native"))

        if rec.get("lab_tests"):
            st.subheader("Recommended Lab Tests")
            st.write(", ".join(rec["lab_tests"]))

        st.subheader("Follow-Up Advice")
        st.write(f"**English:** {rx.get('follow_up_english', '')}")
        st.success(f"**{p_lang_label}:** {translated.get('follow_up_native', '')}")


    spoken_parts = [
        f"{m.get('medicine_name_english')}. {m.get('patient_instruction_native')}"
        for m in translated.get("medicines", [])
    ]
    if translated.get("follow_up_native"):
        spoken_parts.append(translated["follow_up_native"])
    full_speech = " . ".join(spoken_parts)
    if full_speech.strip():
        play_speech(full_speech, rec["patient_language"], ("slip", rec["token_number"]),
                    "🔊 Listen to Full Prescription Instructions")

    st.caption("Tip: Press Ctrl+P (or Share → Print on mobile) to print or save this slip as a PDF.")
