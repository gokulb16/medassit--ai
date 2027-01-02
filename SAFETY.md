# Medica AI review and rollout

Use synthetic data until the clinic has reviewed the workflow, translations, permissions and data handling. Run with Python 3.11+ for the tests.

    python -m pip install -r requirements.txt
    python -m unittest -v
    python server.py

Keep GEMINI_API_KEY, SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in Streamlit Secrets. GEMINI_MODEL remains optional. Demo PIN is synthetic-only. In connected mode, use individual Supabase Auth accounts, a separate public API key, and the explicit staff UUID allowlist. Missing configuration disables live staff access. After five failures this session pauses login for one minute. Access expires after 15 minutes on the next interaction. Lock before leaving the screen. Session limits alone are not centralized throttling. Verify provider rate limits and stronger authentication policies before production.

## Patient data

The app uses a privileged server client. [Supabase service keys can bypass RLS](https://supabase.com/docs/guides/database/postgres/row-level-security). Never expose them to browsers, logs or source control. Remove unused grants and replace privileged operations with narrowly scoped roles or reviewed functions before deployment. No database changes were applied. No live policies, logs or grants were available for inspection.

Run these read-only checks in the target Supabase SQL editor. Verify RLS is enabled, review every policy and grant, and test with synthetic patients in separate sessions. For this server-only design, anonymous and unrelated logged-in clients should have no direct consultation access.

```sql
select relrowsecurity from pg_class where oid = 'public.consultations'::regclass;
select roles, cmd, qual, with_check from pg_policies
where schemaname = 'public' and tablename = 'consultations';
select grantee, privilege_type from information_schema.table_privileges
where table_schema = 'public' and table_name = 'consultations';
```

Patient slips use the consultation ID returned by the insert in the same session. Printed queue tokens do not grant access. End the patient session on shared devices. After a reload, ask authorized staff to retrieve the slip. Verify deletion schedules for transcripts and identifiers, restrict log access and review consent for Gemini, Supabase and Google speech processing.

## Emergency workflow

The manual help control and phrase checks work without a Gemini response after startup. Voice requires transcription first; guided mode is text-only. A match interrupts questioning and shows immediate instructions. Staff are not automatically contacted. Sending a note is optional and requires a working database. Staff must refresh the queue, which prioritizes flags within the currently retrieved waiting records. The app cannot replace monitored emergency dispatch.

The examples in safeguards.py are conservative and incomplete. Historical or negated statements can trigger alerts. Unrecognized wording can miss an emergency. Have local clinicians and native speakers review the prompts and test simulated incidents in all five languages. Software tests do not establish clinical accuracy.

- [MedlinePlus warning signs](https://medlineplus.gov/ency/article/001927.htm)
- [India Ministry of Home Affairs emergency response](https://www.mha.gov.in/scheme/dial-112-emergency-response-support-system-erss)

## Patient-first clinic release

By default, the app is a **synthetic demo** using isolated in-memory clinical records. The separate appointment service keeps a local SQLite ledger. See [booking security and retention](BOOKING.md). Live mode requires explicit configuration. In connected mode, AI failure triggers guided questions and a raw, unassessed clinical brief; database failure must never be presented as a successful submission. A downloaded symptom note is unverified and may contain sensitive information. Do not store it on shared devices.

Voice transcripts must be reviewed; a possible emergency in the unconfirmed transcript still interrupts intake. Neither a local phrase check nor an AI flag establishes that the patient is safe. Staff queue requests first filter waiting visits and order persistent red flags; the queue remains bounded and requires manual refresh. A live clinician must monitor the clinic independently of the application.

Translations are draft-only until a staff reviewer checks the original medicine details, names, dosage, duration, clinical context and native-language content. The software validates list completeness and medicine name agreement but cannot validate dosage translation, medical correctness or reviewer credentials. All prescribing remains the clinician's responsibility. Previously approved legacy slips may lack these new checks.

Suggested staging check: verify consultations has id, token_number, created_at, patient_name, patient_phone, demographics, patient_language, doctor_language, consent_given, status, red_flag_detected, transcript, clinical_summary, vitals, lab_tests, prescription. Inspect column types/defaults and indexes. The optional SQL template is unexecuted; service_role can bypass RLS. The single-clinic service role remains a prototype limitation; never share a deployment across unisolated clinics.

Official navigation resources: https://hem.nha.gov.in/search (empanelled facility search); https://pmjay.gov.in/ (scheme information). Confirm capacity, cost and eligibility directly. Emergency number source: https://mha.gov.in/nirbhayaerss-section. This app does not book, dispatch, monitor or verify current facility capacity.

Before pilot: obtain clinician and language review, test individual identity, audit coverage and authorization independently, define retention and consent, perform independent privacy and clinical safety assessment, conduct low-bandwidth and assistive technology testing, and exercise manual failover with staff. Do not claim device-level offline access beyond the local demo.

## Clinic Pro staging changes

The new additive migration `database/staging_clinic_pro.sql` adds a unique request ID, an urgent acknowledgement timestamp and actor, and an audit table. It must be reviewed and applied in staging before enabling the updated connected workflow. No live SQL has been executed. The request ID is generated server-side for each check-in; recovery is scoped to that ID, not the printed token. Use separate browser sessions to test patient and staff access.

Staff account sign-in uses the public key and individual email/password; the server verifies the access token against Supabase Auth and compares the returned UUID to an explicit allowlist. Auth clients are not shared across sessions. The server service-role client is separate. An audit insert is required before staff access and write requests. These records do not prove a write succeeded and are not atomic with writes. Independent DB and security review, strong passwords, MFA or equivalent provider policy, centralized throttling, backups, monitoring, retention and a multi-clinic authorization design are still required. No live staff credentials or policies have been tested.

An urgent acknowledgement is only a staff action record, not clinical clearance. Flagged cases retain their alert. The doctor-selected follow-up calendar file is a personal reminder, not an appointment or an automatic outreach service. Warn people before saving health information to a shared device.

References: https://supabase.com/docs/reference/python/auth-getuser and https://supabase.com/docs/reference/python/auth-signinwithpassword.
