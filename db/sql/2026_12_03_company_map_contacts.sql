-- Labor V5.12, additive optional Contacts fields; no row or issued-document rewrite.
BEGIN;
ALTER TABLE public.companies ADD COLUMN IF NOT EXISTS google_maps_url text;
ALTER TABLE public.companies ADD COLUMN IF NOT EXISTS waze_url text;
NOTIFY pgrst, 'reload schema';
COMMIT;
