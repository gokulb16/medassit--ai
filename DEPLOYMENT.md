# Publish a connected Medica AI clinic

The existing GitHub Pages website is a synthetic practice walkthrough. It cannot host the Python API, securely store a service key, or send its demo records to another device. The full application runs independently of ChatGPT on an HTTPS Python host, with shared Supabase storage.

## Architecture

- Patient phone/browser → HTTPS website → Streamlit check-in (text, voice transcription, Gemini follow-up questions).
- After patient consent, the server inserts the reviewed report and original transcript into the single clinic's Supabase table. With `MEDICA_PILOT_DATA_ONLY=true`, the app uses `medica_pilot_consultations` and `medica_pilot_audit_events`, never the original consultation records. A retry uses the same request UUID.
- Doctor's separate phone/browser → same HTTPS website → staff email/password sign-in → Supabase Auth verifies identity and the server checks the allowlist → audited queue access.
- Choose **Refresh queue** to retrieve new visits. The queue is not a continuously monitored emergency service. Patients should not wait for a digital response in an emergency.
- Website and signed Twilio WhatsApp webhook use the same appointment ledger in Supabase. The free host is stateless; no appointment records depend on its filesystem. The pilot uses a bounded JSONB snapshot with an atomic revision check to prevent concurrent overwrites; migrate to a relational appointment service before high-volume use. WhatsApp remains disabled until the separate provider and signing configuration are complete.

This is a single-clinic connected test environment. It must not receive actual patient data until the clinic, clinicians, and privacy/security reviewers complete the launch gates in [SAFETY.md](SAFETY.md) and [PILOT.md](PILOT.md). The configuration initially displays an invented-data-only warning.

## 1. Prepare Supabase

Use a dedicated **staging** project. If using the existing Supabase project, verify ownership and authorization first, and back up and inspect its schema, existing privileges, other applications and data.

- In a **new empty** staging project only, run [database/bootstrap_clinic.sql](database/bootstrap_clinic.sql) in the SQL Editor. It creates the expected consultation fields and audit table, with server-only grants and RLS.
- If the project already contains the consultations table, do **not** run the bootstrap. Review the existing schema, [database/staging_clinic_pro.sql](database/staging_clinic_pro.sql) and [database/staging_privacy_review.sql](database/staging_privacy_review.sql). Apply only authorized, reviewed migrations in staging first.
- In Authentication, disable public sign-ups; provision each authorized doctor as an individually verified user. Keep credentials private and use strong unique passwords. Copy the user UUIDs from Authentication → Users.
- In project settings, locate the API URL, **server-only** secret/service-role key and separate public anon/publishable key. Put the values into the hosting environment only. Never commit them, include them in a URL, send them in chat or write them into the browser application.
- Verify both anonymous and ordinary authenticated requests cannot access the consultation or audit tables. Test one allowlisted and one non-allowlisted account through the application's staff login. See [Supabase data security](https://supabase.com/docs/guides/database/secure-data) and [API security](https://supabase.com/docs/guides/api/securing-your-api).

For **synthetic-only connected hosting**, apply [database/pilot_isolation.sql](database/pilot_isolation.sql) once. This creates a separate protected clinical record store; do not mix existing records with the pilot. Apply the original-table security remediation separately after the owner approves.

Apply [database/cloud_booking.sql](database/cloud_booking.sql) after reviewing the staging schema and backing up existing data. It creates an independent booking-only record. Do not copy a real-world appointment database into the connected test site. The server-only service role needs SELECT and UPDATE, with no direct public grants.

## 2. Provision the HTTPS host

The [Render Blueprint](render.yaml) and Dockerfile target the feature branch on the **free** web-service plan in Singapore, with no attached disk. Storage is in Supabase. Free hosting sleeps after inactivity, may cold-start slowly, has monthly usage limits, and is not appropriate for operational healthcare. Supabase free projects can pause too. Neither free tier guarantees continuously available service. Review [Render free services](https://render.com/docs/free) and [Supabase project pausing](https://supabase.com/docs/guides/platform/free-project-pausing).

1. In the Render account, connect GitHub and authorize access to the Medica AI repository. Create a Blueprint from the repository and the branch containing this file. Confirm the free plan and no paid resources before continuing. Keep service deployment manual until review; if you later merge the PR, update the configured branch to main.
2. Fill the environment variables in Render's protected settings:

| Variable | Value |
|---|---|
| MEDICA_LIVE_MODE | true |
| MEDICA_PILOT_DATA_ONLY | true (fictional-data setup and testing only) |
| GEMINI_API_KEY | Your own Gemini API key (voice and AI follow-ups; guided text works without it) |
| GEMINI_MODEL | A model supported by that Gemini project for text, JSON, image and audio |
| SUPABASE_URL | Staging project HTTPS URL |
| SUPABASE_SERVICE_ROLE_KEY | Server-only Supabase secret/service-role key |
| SUPABASE_ANON_KEY | Separate public anon/publishable key |
| MEDICA_STAFF_USER_IDS | Comma-separated authorized staff UUIDs |
| CLINIC_NAME | Medica AI Test Clinic for fictional-data testing |
| CLINIC_ADDRESS, CLINIC_PHONE | Required for non-pilot clinic use; never invent details |
| BOOKING_BACKEND | supabase (the Blueprint sets this) |

3. Deploy. Record the exact HTTPS origin from the provider, not a guessed service URL. Check `/api/health` returns `{"status":"ok"}` (only liveness, not readiness). Open `/api/state` and confirm `demo: false`, `pilot: true`, `ready: true` before testing booking. Open the actual patient and staff screens to verify the clinical services, too.
4. Share the HTTPS root address for the website. Patient check-in: `/patient/check-in`; staff dashboard: `/doctor/login`; schedule manager: `/staff/schedule`. These must be on the same hosted origin. A patient does not need a ChatGPT account or a staff login.
5. Set up Twilio only if desired, using [BOOKING.md](BOOKING.md), with a registered approved WhatsApp sender, exact HTTPS callback URL, provider auth token and random server-only booking pepper. Test both valid and rejected webhook signatures. WhatsApp messages are for booking only, not clinical intake.

## 3. Prove persistence with separate devices

Use invented data, not a real medical record.

1. On device A, open the new hosted site, select a language and start check-in. Enter an invented complaint, answer a follow-up, test voice transcription with an invented recording, then send. Confirm the site shows a clinic token.
2. On device B (a different browser or private window), open the staff dashboard. Verify no patient list is visible before signing in. Sign in with the assigned test staff account; refresh the queue. Confirm the correct name, summary, and original responses appear exactly once.
3. Submit another invented report on device C and refresh on B. Confirm both are available; check that a different, non-allowlisted staff identity cannot access them. Revoke the test staff identity, then check that its next privileged operation fails.
4. Restart/redeploy the host after a synthetic consultation and appointment. Sign in in a new session and verify records and the appointment remain stored. Test a duplicate check-in request, contention for one time slot, and failure of the AI service; make sure no unconfirmed submission is displayed as recorded.
5. Verify outside the clinic network on a phone and low-data connection. Do not turn on real-patient use until independent clinical and security reviews pass.

## 4. Optional: link the existing GitHub Pages address

After verifying the actual connected HTTPS service, run:

```sh
python build_practice.py --clinic-url https://YOUR-VERIFIED-CLINIC-HOST --output /tmp/medica-pages/index.html
```

Publish that single output as `index.html` on the existing `gh-pages` branch. It adds a clearly labelled link to the connected website above the fictional-data walkthrough. It never includes credentials or handles patient records. Do not publish a guessed or unverified URL.

## Costs, ongoing availability and responsibility

No ChatGPT subscription or ChatGPT-hosted website is needed. The independent hosting account, Supabase, Gemini API and optional Twilio account must remain active. Their own quotas, costs, retention and service policies apply. The free-tier ledger is capped at 2 MB to prevent unbounded reads. If it reaches capacity it rejects further writes rather than losing appointments. Arrange and test restore procedures, encrypted backups, retention/deletion, staff account management, uptime and monitoring before accepting actual patient data. The host configuration and automated tests cannot certify clinical accuracy, licensing, data-protection compliance or uptime.
