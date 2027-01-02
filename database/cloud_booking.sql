-- New server-only appointment storage for a bounded, single-clinic pilot.
-- Clinical summaries remain in the separate consultations table.
BEGIN;
CREATE TABLE IF NOT EXISTS public.medica_booking_state (
  site text PRIMARY KEY CHECK (site = 'clinic'),
  revision bigint NOT NULL DEFAULT 0 CHECK (revision >= 0),
  state jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(state) = 'object'
                                        AND octet_length(state::text) <= 2400000)
);
INSERT INTO public.medica_booking_state(site) VALUES ('clinic') ON CONFLICT (site) DO NOTHING;
ALTER TABLE public.medica_booking_state ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.medica_booking_state FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, UPDATE (revision, state) ON TABLE public.medica_booking_state TO service_role;
COMMIT;
