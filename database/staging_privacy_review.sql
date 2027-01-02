-- OPTIONAL STAGING TEMPLATE: review against the existing schema and every dependent app.
-- Never run against production until clinic authorization, backups, and grant testing.
-- This server-only architecture does not need direct access by anon/authenticated.
-- Does NOT restrict the service_role server credential or supply multi-tenant authorization.
BEGIN;
ALTER TABLE public.consultations ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.consultations FROM anon, authenticated, PUBLIC;
COMMIT;

-- Review residual policies, grants, routines/views and service-role access.
SELECT roles, cmd, qual, with_check
FROM pg_policies WHERE schemaname='public' AND tablename='consultations';
SELECT grantee, privilege_type
FROM information_schema.table_privileges
WHERE table_schema='public' AND table_name='consultations';
