-- PostgREST applies this setting to the Companies dashboard RPC transaction.
begin;

alter function public.platform_admin_company_dashboard_v3(uuid, integer)
    set statement_timeout = '0';

notify pgrst, 'reload schema';

commit;
