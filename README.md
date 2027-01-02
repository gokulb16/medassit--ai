# Medica AI | Appointments and clinic visits

A multilingual, voice-enabled clinic intake and clinician review prototype for rural and semi-urban India. Medica AI assists communication; it does not diagnose, prescribe, determine whether it is safe to wait, or dispatch emergency services.

## Start the demo (no API keys required)

**Quick walkthrough** — In the release ZIP, open `Open-Practice.html` in your browser. No installation or account is needed. Use only fictional examples. Choose **Describe symptoms** and try the built-in example. Enter your answer or consent to browser dictation. Review the answers, choose **Send to demo dashboard** and open the doctor dashboard. This walkthrough is limited to one fictional case in one tab and resets on reload. Your browser may process voice through its own speech provider. The browser can rank prewritten questions using an already available English on-device language model. Other devices and languages use adaptive guided questions. The dashboard displays a structured question-and-answer summary. No real doctor receives this demo. To regenerate it from the repository run `python build_practice.py`.

**Full app** — Use Python 3.11 or 3.12. Run these commands from this folder.

```sh
python -m pip install -r requirements.txt
python server.py
```

Windows: double-click `Start-Medica.cmd` after installing Python (with Add Python to PATH).
macOS/Linux: run `bash start-medica.sh`. The first run downloads dependencies; subsequent demo runs do not require Gemini or Supabase. Browser speech depends on installed local voices.

Open **http://localhost:8501**. Launching just `app.py` omits the web portal and the WhatsApp webhook.

### Try appointment booking

1. Open **Book a visit**, pick a time and confirm. Save the reference, print a ticket, listen to the time with a supported local voice or add a calendar reminder.
2. Open **Book via WhatsApp**. In practice mode, press **BOOK**, **2** for Tamil, **1** for the first time and **YES**. The web reservation is excluded. Use **STATUS**, **MOVE**, **CANCEL** and **BACK** to try changes.
3. Open **Manage schedule** in the footer in this browser. Enter **73190582** in the synthetic demo only. Check both appointments. Use **Manage availability** to open a block of half-hour times or close one time. **Clinic demos** holds requests for follow-up.
4. Use **My appointment** for the web reservation. Cancelling a visit releases the time. Clearing browser access leaves a connected reservation in place. The demo schedule is isolated per browser cookie and stored in `.clinic-data/`.

No ChatGPT subscription is required. The connected server uses its own Gemini, Supabase and optional Twilio accounts.

See [BOOKING.md](BOOKING.md) for Twilio, staging, deployment and operating limits.

### Try a clinical visit

1. Choose **Describe symptoms** or **Patient check-in**. Select a preferred language, consent to the synthetic-data demo, and start check-in.
2. Type invented symptoms, answer guided questions, and submit.
3. Open Doctor in the same browser tab; enter demo PIN **73190582**.
4. Review the intake, record vitals and a clinician-entered care plan. Enter patient-language instructions manually, prepare a draft, review and approve.
5. Open My slip to see the released visit. Find care links to official resources.

Clinical demo visits exist only in the current Streamlit session; refreshing the browser or restarting the server may discard them. Do not use real health information.

## Connected clinic integration

For the permanent, cross-device deployment (website, database, and booking), follow [DEPLOYMENT.md](DEPLOYMENT.md). The public GitHub Pages practice site is not a connected clinic.

Only enable a separate reviewed pilot environment after clinicians, privacy/security reviewers and the clinic owner authorize it. Copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml` on the server or set equivalent environment variables. Never commit a real secret.

- Create individual staff accounts in **Supabase Authentication → Users**, with strong passwords and verified identities. Do not expose public staff account creation. Copy the users' UUIDs.
- Review and apply `database/staging_clinic_pro.sql` to a staging database using the existing consultation schema. Do not run this unreviewed on a production project.
- Set `MEDICA_LIVE_MODE = true`, Gemini key, Supabase URL/service-role key, public anon/publishable key (`SUPABASE_ANON_KEY`), and comma-separated staff UUIDs (`MEDICA_STAFF_USER_IDS`). The old shared PIN is disabled in live mode. Each clinician signs in with their own email and password.
- Non-allowlisted accounts are rejected. Auth-service token verification and an audit record are required for privileged operations. To revoke app access, remove the UUID from Secrets and disable the staff account; validate revocation in staging. Sessions time out after 15 minutes.
- Use the existing `consultations` schema described in SAFETY.md and the new additive staging migration.
- Select a Gemini model accessible to your account with text, structured output, image and audio support (default `gemini-3.5-flash-lite`).
- A connected synthetic-only pilot uses separate `medica_pilot_consultations` and `medica_pilot_audit_events` tables; apply `database/pilot_isolation.sql` before enabling it. Free hosting can use the Supabase appointment ledger by setting `BOOKING_BACKEND=supabase` after the separate cloud-booking migration. Voice recordings are transcribed and presented for correction. Google TTS is opt-in. AI outages fall back to guided questions and unassessed clinician review.
- Keep the privileged key on the server. Review every processor that receives data. Each deployment supports one clinic.

Do not deploy for real patients until independent review, actual identity and grant testing, retention controls, monitoring, and a locally staffed emergency procedure have been established. If expanding to multiple clinics, implement tenant-level isolation before onboarding them. Test the actual service credentials, database and all languages in staging first.

## Clinical workflows, accessibility and patient-first technology

| Goal | Implemented | Still needed before real deployment |
|---|---|---|
| Clinical workflow | Prioritized queue, search, urgent acknowledgement, vitals, source transcript, clinician plan, two-step translation release, completed visit history | EHR interoperability, clinical validation and multi-clinic authorization |
| Accessibility | Guided prompts in five languages, bilingual main intake controls, audio in connected mode, local voice playback in demo, text fallback, patient-controlled handover | Native-speaker usability studies, accessibility audit on low-cost Android devices |
| Patient-first care | Explicit consent, optional identifiers, independent emergency prompts, retry-safe submission, private printable slip, clinician-assigned follow-up reminders, official care navigation | Verified local clinic directories, monitored referrals, data-retention policy, patient testing |

## What changed in Clinic Pro

- Individual live staff identities verified by Supabase Auth, with explicit UUID allowlisting. Demo PIN remains synthetic-only.
- Access/write requests are logged without clinical text. Audit failure prevents staff actions. This is not a transactional clinical audit or an independently reviewed compliance system.
- Unique check-in request IDs prevent duplicate insertions on a retry, enforced by the staging migration.
- Staff can acknowledge an urgent flag without clearing it. No patient is treated as safe based on the acknowledgment.
- Clinician-approved visit summary is available as an escaped, offline printable HTML file; optional calendar download contains only a generic date and title.
- Queue fetches a small summary for each row; full details are fetched only for the selected visit.

## Tests

```sh
python -m unittest -v
```

Tests use invented data, temporary SQLite and in-memory records, and mocked external services. They test software behavior, not medical accuracy. See SAFETY.md for pilot gates.

Team: Gokul B, Harshavardan GV, Rushil kumaar A. Faculty mentor: Geetha Ganesh.
