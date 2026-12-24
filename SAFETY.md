# Medica AI review and rollout

Use synthetic data until the clinic has reviewed the workflow, translations, permissions and data handling. Run with Python 3.11+ for the tests.

    python -m pip install -r requirements.txt
    python -m unittest -v
    streamlit run app.py

Keep GEMINI_API_KEY, SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in Streamlit Secrets. GEMINI_MODEL remains optional. Set DOCTOR_PIN to a randomly generated quoted string of 8–16 digits. Missing or invalid values disable staff access. After five failures this session pauses login for one minute. Access expires after 15 minutes on the next interaction. Lock before leaving the screen. A shared PIN and session limits cannot provide staff identities, audit trails or cross-session rate limits. Use individual accounts and centralized throttling before production.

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

The manual help control and phrase checks work without a Gemini response after startup. Voice requires transcription first. A match interrupts questioning and shows immediate instructions. Staff are not automatically contacted. Sending a note is optional and requires a working database. Staff must refresh the queue, which prioritizes flags within the latest 30 records. The app cannot replace monitored emergency dispatch.

The examples in safeguards.py are conservative and incomplete. Historical or negated statements can trigger alerts. Unrecognized wording can miss an emergency. Have local clinicians and native speakers review the prompts and test simulated incidents in all five languages. Software tests do not establish clinical accuracy.

- [MedlinePlus warning signs](https://medlineplus.gov/ency/article/001927.htm)
- [India Ministry of Home Affairs emergency response](https://www.mha.gov.in/scheme/dial-112-emergency-response-support-system-erss)
