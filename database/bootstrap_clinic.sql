-- FRESH, dedicated STAGING Supabase project only.
-- Intentionally fails if any of these tables already exists.
-- For an existing project, use staging_clinic_pro.sql after schema/grant review.
BEGIN;

CREATE TABLE public.consultations (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  token_number bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
  created_at timestamptz NOT NULL DEFAULT now(),
  client_request_id uuid NOT NULL UNIQUE,
  patient_name text NOT NULL,
  patient_phone text,
  demographics jsonb NOT NULL DEFAULT '{}',
  patient_language text NOT NULL,
  doctor_language text NOT NULL DEFAULT 'en-IN',
  consent_given boolean NOT NULL CHECK (consent_given),
  status text NOT NULL DEFAULT 'WAITING' CHECK (status IN ('WAITING', 'COMPLETED')),
  red_flag_detected boolean NOT NULL DEFAULT false,
  transcript jsonb NOT NULL DEFAULT '[]',
  clinical_summary jsonb NOT NULL DEFAULT '{}',
  vitals jsonb NOT NULL DEFAULT '{}',
  lab_tests jsonb NOT NULL DEFAULT '[]',
  prescription jsonb,
  medica_acknowledged_at timestamptz,
  medica_acknowledged_by uuid
);

CREATE INDEX medica_consultations_waiting_idx
  ON public.consultations (status, red_flag_detected DESC, created_at);

CREATE TABLE public.medica_audit_events (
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

ALTER TABLE public.consultations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.medica_audit_events ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.consultations FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON TABLE public.medica_audit_events FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE ON TABLE public.consultations TO service_role;
GRANT SELECT, INSERT ON TABLE public.medica_audit_events TO service_role;
REVOKE ALL ON SEQUENCE public.consultations_token_number_seq FROM PUBLIC, anon, authenticated, service_role;
GRANT USAGE, SELECT ON SEQUENCE public.consultations_token_number_seq TO service_role;

COMMIT;

-- No direct access to medical records from a browser, even with the publishable key.
-- The service role bypasses RLS: secure it on the server and test grants and
-- any inherited privileges, custom functions, views and dependent applications.
-- Clinical approval and the retention/backup/access plan are separate launch gates.
