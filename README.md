# Medica AI Clinic Pro — Patient-first clinic workspace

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

- Create individual staff accounts in **Supabase Authentication → Users**, with strong passwords and verified identities. Do not expose public staff account creation. Copy the users' UUIDs.
- Review and apply `database/staging_clinic_pro.sql` to a staging database using the existing consultation schema. Do not run this unreviewed on a production project.
- Set `MEDICA_LIVE_MODE = true`, Gemini key, Supabase URL/service-role key, public anon/publishable key (`SUPABASE_ANON_KEY`), and comma-separated staff UUIDs (`MEDICA_STAFF_USER_IDS`). The old shared PIN is disabled in live mode. Each clinician signs in with their own email and password.
- Non-allowlisted accounts are rejected. Auth-service token verification and an audit record are required for privileged operations. To revoke app access, remove the UUID from Secrets and disable the staff account; validate revocation in staging. Sessions time out after 15 minutes.
- Use the existing `consultations` schema described in SAFETY.md and the new additive staging migration.
- Select a Gemini model accessible to your account with text, structured output, image and audio support (default `gemini-3.5-flash-lite`).
- Voice recordings are transcribed and presented for correction. Google TTS is opt-in. AI outages fall back to guided questions and unassessed clinician review.
- Clinic data stays on the server. The service role is still privileged; this is a single-clinic architecture, not multi-tenant authorization.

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

Tests use invented data, local in-memory records, and mocked external services. They test software behavior, not medical accuracy. See SAFETY.md for pilot gates.

Team: Gokul B, Harshavardan GV, Rushil kumaar A. Faculty mentor: Geetha Ganesh.
