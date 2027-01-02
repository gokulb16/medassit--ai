# Appointment and WhatsApp operations

## What runs where

| Version | Booking storage | Clinical flow | WhatsApp |
| --- | --- | --- | --- |
| Browser walkthrough | Fictional data in one tab until reload | Voice or typed fictional check-in and same-tab doctor review | Simulated buttons |
| Python demo | Local SQLite separated by a random browser cookie | Streamlit session, synthetic data only | Practice mode uses the Python conversation logic |
| Configured Python server | One persistent SQLite file for one clinic | Existing Supabase and Gemini integrations | Incoming Twilio WhatsApp webhook with signed requests |

One general consultation lasts 30 minutes, in India Standard Time. A single calendar supports one booking per time. Clinicians must separately verify the person at arrival. A booking reference grants no clinical record access. Clinical check-in and the visit summary use a separate session. Use this release for testing before a supervised clinic pilot.

## Start the server

Run `python server.py` after installing the requirements. The default address is `http://localhost:8501`. The Windows launcher is `Start-Medica.cmd`. Select the **Schedule** view to manage hours, arrivals, no-shows, completed visits and demo enquiries. Refresh to see changes made by another device.

For a hosted pilot use one server process and an encrypted, backed-up local disk. Serve at the origin root over HTTPS with WebSocket support for Streamlit. Bind the service using `MEDICA_HOST` and `PORT`. An example container build uses `docker build -t medica .` and `docker run --rm -p 127.0.0.1:8501:8501 medica` for a local demo. Attach a writable persistent volume for connected mode. The image runs as UID 10001. Do not rely on ephemeral storage or multiple replicas with separate calendars. Static hosting and the normal Streamlit-only entry point cannot serve the webhook.

## Connect a staging clinic

1. Follow the identity, staging SQL, and Gemini steps in [README.md](README.md). Use only synthetic data. Keep secrets in the host secret store or a private `.streamlit/secrets.toml`. If any key was disclosed, rotate it before use. Do not put secrets in the browser, chat or Git.
2. Configure `MEDICA_LIVE_MODE=true`, `CLINIC_NAME`, `CLINIC_ADDRESS`, `CLINIC_PHONE` and an absolute `BOOKING_DB` path such as `/data/medica.sqlite3`. Use a new private path outside public folders and separate from the demo database. The service creates tables on first use. Protect the disk, backups and access to records.
3. Verify staff login, lock and revocation with individual accounts. All allowed staff currently share the clinic schedule, clinical access and clinic enquiries. Do not give this access to reception-only personnel. Define narrower roles before doing so.
4. Open **Schedule → Manage availability**. Publish the first and last start times for each block, up to 30 days ahead. Publish separate morning and afternoon blocks to leave a lunch break. Publishing an interval reopens previously closed times in it. Existing bookings remain reserved. No hours are invented for a connected clinic.
5. Book from a different browser. Compare the reference with the staff schedule. Test cancellation and refresh. Run the safeguards and review checklist in [SAFETY.md](SAFETY.md) and [PILOT.md](PILOT.md).

## Connect WhatsApp using Twilio

1. Use a [Twilio WhatsApp Sandbox](https://www.twilio.com/docs/whatsapp/sandbox) for staging. Follow the console instructions to join the sandbox from a test phone. Use an approved business sender for a rollout.
2. Set `WHATSAPP_NUMBER` to the Twilio sender in E.164 format with the plus sign and without the `whatsapp:` prefix. Set `TWILIO_AUTH_TOKEN` from that Twilio account. Generate a private random `BOOKING_PEPPER` on the server with `python -c "import secrets;print(secrets.token_urlsafe(32))"`. Keep it stable. Changing it breaks the connection to past senders.
3. Set `WHATSAPP_WEBHOOK_URL` to the exact public HTTPS URL ending in `/webhooks/whatsapp` without a query or trailing slash. In Twilio set **When a message comes in** to that same URL and method **POST**. Restart the Python app. Keep [Twilio signature validation](https://www.twilio.com/docs/usage/webhooks/webhooks-security) enabled. Check that forwarded request parameters and the public URL match. Never use the static preview link as a webhook.
4. Send **BOOK** from the test phone. Select **1** English, **2** Tamil, **3** Hindi, **4** Telugu or **5** Malayalam. Reply with a time number, **0** for more or **BACK** to exit. **YES** confirms. Save the reference. Use **STATUS**, **MOVE**, **CANCEL** or **LANG**. A pending selection times out after 15 minutes. Check status after an interrupted reply. Only the confirmed response reserves a time.
5. Verify the same time disappears from the web app and the reservation appears on the staff schedule. Repeat with a changed or cancelled appointment. Test a closed slot, no availability, unsigned webhook, provider outage and simultaneous requests. Record provider fees separately.

No automatic WhatsApp reminders or outbound campaigns run here. The website opens a prefilled message for the patient to send. A printable ticket and calendar download provide reminders without a messaging job. Calendar imports need updating by the patient after a change. Clinic demo enquiries are saved for staff review and do not send email.

## Limits and review before patient use

- One active appointment per browser cookie and one per WhatsApp sender. These are independent. Different devices can make separate bookings. Use one channel. Browser access is a bearer cookie valid for up to 31 days. Clear access after recording the reference on a shared device. A lost cookie requires staff help. Never use the reference as identity proof.
- The web reservation stores time, state, channel, reference and coded owner. The WhatsApp handler stores a keyed sender identifier, message IDs, generated replies and temporary menu choices. Twilio and WhatsApp still process numbers and messages. Keep medical data out of this channel. Suppress payload and cookie logging throughout the hosting stack and review vendor retention, access and consent.
- Menu cleanup runs on subsequent messages. Reply and web retry caches are pruned on subsequent respective requests after two days. No automatic purge covers appointments, events, backups or clinic enquiries, which include work email. Agree a deletion policy, implement it and test recovery before use.
- A booked visit without a recorded arrival is marked missed after two hours when the schedule or current visit is next checked. This is an administrative state only. Manually resolve no-shows, arrivals, late changes and cancellations with patients. The app cannot notify a patient of a staff cancellation.
- Review the clinic phone, staffed hours, translations, local voice support, access controls, rate limiting, backup restoration, patient verification and abuse controls. The web portal has a basic process-local request limit only. Unauthenticated bookings need anti-abuse controls before public access.
- For emergencies in India use [112](https://www.mha.gov.in/index.php/hi/nirbhayaerss-section). No identification of warning phrases can guarantee detection. The app cannot dispatch help or establish that waiting is safe.

## GitHub deployment

The separate `gh-pages` branch contains only the public walkthrough and its assets. To recreate a standalone copy, run `python build_practice.py`. Use only fictional details. The browser walkthrough includes prewritten follow-ups, optional local question selection in English on supported devices, a local dashboard and simulated appointments.

For a real connection between a patient phone and a clinician computer, deploy the Python code from the reviewed branch to an HTTPS server. Use `python server.py` as the start command. Provide the settings from the example secrets file through the host’s protected settings. Neither Gemini credentials nor privileged Supabase keys belong on GitHub Pages. Test with two devices and fictional patients before any clinical use. A clinic must arrange independent privacy and clinical review.
