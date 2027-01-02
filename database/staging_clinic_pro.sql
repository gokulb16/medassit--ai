-- Medica AI Clinic Pro: STAGING-ONLY migration for the existing public.consultations table.
-- Confirm schema, backups, grants and dependent applications before running.
-- This is deliberately additive; no existing consultation is deleted or rewritten.
BEGIN;

ALTER TABLE public.consultations
  ADD COLUMN IF NOT EXISTS client_request_id uuid,
  ADD COLUMN IF NOT EXISTS medica_acknowledged_at timestamptz,
  ADD COLUMN IF NOT EXISTS medica_acknowledged_by uuid;

CREATE UNIQUE INDEX IF NOT EXISTS medica_consultations_request_uidx
  ON public.consultations (client_request_id)
  WHERE client_request_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS medica_consultations_waiting_idx
  ON public.consultations (status, red_flag_detected DESC, created_at);

CREATE TABLE IF NOT EXISTS public.medica_audit_events (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  occurred_at timestamptz NOT NULL DEFAULT now(),
  actor_id uuid NOT NULL,
  event_type text NOT NULL CHECK (event_type IN (
    'staff_login', 'queue_access', 'visit_access', 'vitals_write_requested',
    'brief_translation_requested', 'urgent_acknowledgement_requested',
    'release_requested', 'slip_list_access', 'slip_access'
  )),
  consultation_id text
);
ALTER TABLE public.medica_audit_events ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.medica_audit_events FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT ON TABLE public.medica_audit_events TO service_role;
ALTER TABLE public.consultations ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.consultations FROM PUBLIC, anon, authenticated;

COMMIT;

-- Audit events are access/write-request records, not transactional outcome records.
-- Only trusted DB administrators should export them. Review inherited privileges,
-- functions, views, SECURITY DEFINER routines and service role access separately.
-- Verify with test users from another browser before enabling live clinical use.
