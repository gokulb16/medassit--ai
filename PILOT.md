# Medica AI: evidence-first pilot plan

## Pilot decision
Build an assisted intake and clinician communication product. Do not present it as a medical diagnosis service or autonomous triage system. Pilot with one clinic and one designated clinical lead before attempting scale.

## Gate 1 — software and privacy
- Deploy only the synthetic demonstration until the staging migration, authenticated staff, revoked account, unauthorized user, patient isolation, consent, retention, backup and restore tests have passed independently.
- Test the connected model, voice-to-text, language matching, audio on actual devices and network failure behavior. Verify all five native-language screens and exports with bilingual reviewers.
- Conduct a supervised emergency drill. Staff must remain directly available; an app acknowledgement or queue token is not a dispatch.

## Gate 2 — clinical and accessibility review
- Have clinicians review patient-intake prompts and summaries against synthetic and consented pilot examples.
- Have native speakers review the five languages, translations of prescribed instructions, literacy and assistive-technology usability.
- Test low-cost Android devices, weak connections, microphone permissions and audio playback. Include users who need caregiver or frontline-worker assistance.
- Define a manual fallback; clinicians review every prescription and any follow-up date.

## Gate 3 — measure value, not claims
Record metrics only with clinic approval and collect the minimum necessary de-identified data:
| Measure | Suggested method |
|---|---|
| Intake completion | Count attempts and completed check-ins, not just registered users |
| Patient comprehension | Ask patients to explain clinician-approved instructions back in their preferred language |
| Staff time | Compare supervised intake and documentation time with the clinic's existing workflow |
| Safety | Review every missed or unexpected alert, uncertain submission, and translation correction |
| Accessibility | Track language, audio and assistive-control barriers without storing patient narratives in analytics |
| Economics | Estimate cost per completed visit and ask clinics about willingness to pay |

Stop or revise the pilot if clinicians identify unsafe guidance, material translation errors, data leakage or workflow failures. Do not market clinical effectiveness, diagnostic accuracy, patentability or traction until supporting evidence exists.

## Business direction
Keep patient intake and care-navigation access affordable. Explore clinic subscriptions for workflow software, training and support after documenting value. Integrate with existing care pathways rather than replacing clinicians. Avoid advertising or selling patient data. The product's differentiation should be demonstrated through multilingual comprehension and workflow outcomes, not claimed merely because it uses AI.
