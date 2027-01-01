# Medica AI — Patient-first clinic workspace

A multilingual, voice-enabled clinic intake and clinician review prototype for rural and semi-urban India. Medica AI assists communication; it does not diagnose, prescribe, determine whether it is safe to wait, or dispatch emergency services.

## Start the demo (no API keys required)

Requires Python 3.11 or 3.12. From this folder:

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Windows: double-click `Start-Medica.cmd` after installing Python (with Add Python to PATH).
macOS/Linux: run `bash start-medica.sh`. The first run downloads dependencies; subsequent demo runs do not require Gemini or Supabase. Browser speech depends on installed local voices.

1. Select a preferred language, consent to the synthetic-data demo, and start check-in.
2. Type invented symptoms, answer guided questions, and submit.
3. Open Doctor in the same browser tab; enter demo PIN **73190582**.
4. Review the intake, record vitals and a clinician-entered care plan. Enter patient-language instructions manually, prepare a draft, review and approve.
5. Open My slip to see the released visit. Find care links to official resources.

Demo visits exist only in the current Streamlit session; refreshing the browser or restarting the server may discard them. Do not use real health information.

## Connected clinic integration

Only enable a separate reviewed pilot environment after clinicians, privacy/security reviewers and the clinic owner authorize it. Copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml` locally or configure Streamlit Cloud Secrets. Never commit a real secret.

- Set `MEDICA_LIVE_MODE = true`, Gemini key, Supabase URL/service role key, and a random doctor PIN.
- Use the existing `consultations` schema described in SAFETY.md. Review the optional SQL template before applying to a **staging** project.
- Select a Gemini model accessible to your account with text, structured output, image and audio support (default `gemini-3.5-flash-lite`).
- Voice recordings are transcribed and presented for correction. Google TTS is opt-in. AI outages fall back to guided questions and unassessed clinician review.
- Clinic data stays on the server; direct client data grants should be removed. The shared PIN is not sufficient for a multi-clinic production service.

Do not deploy for real patients until independent review, individual staff authentication, tenancy isolation, consent and retention controls, monitoring, and a locally staffed emergency procedure have been established. Test the actual service credentials, database and all languages in staging first.

## Clinical workflows, accessibility and patient-first technology

| Goal | Implemented | Still needed before real deployment |
|---|---|---|
| Clinical workflow | Prioritized waiting queue, vitals, source transcript, documented clinician plan, reviewed prescription translation, completed visit history | EHR interoperability, role-based staff access and clinical validation |
| Accessibility | Guided prompts in five languages, bilingual main intake controls, audio in connected mode, local voice playback in demo, text fallback, patient-controlled handover | Native-speaker usability studies, accessibility audit on low-cost Android devices |
| Patient-first care | Explicit consent, optional identifiers, emergency prompts without model access, private slip, official care navigation, print and download | Verified local clinic directories, monitored referrals, data-retention policy, patient testing |

## Tests

```sh
python -m unittest -v
```

Tests use invented data, local in-memory records, and mocked external services. They test software behavior, not medical accuracy. See SAFETY.md for pilot gates.

Team: Gokul B, Harshavardan GV, Rushil kumaar A. Faculty mentor: Geetha Ganesh.
