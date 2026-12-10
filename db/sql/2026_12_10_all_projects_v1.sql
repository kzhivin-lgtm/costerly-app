begin;

alter table public.project_versions add column if not exists deleted_at timestamptz;

create or replace function public.create_combined_project_estimate(
    p_company_id text, p_project_id uuid, p_versions uuid[], p_request text, p_draft jsonb
) returns jsonb language plpgsql security definer set search_path=public as $$
declare
    run_key text := 'run_combined_' || p_request;
    estimate_key text := run_key || '_estimate';
    previous jsonb;
    source_count integer;
    file_count integer;
    target record;
    item jsonb;
    cols text;
begin
    if p_request !~ '^[0-9a-f]{32}$' or coalesce(cardinality(p_versions),0) not between 2 and 100 then
        raise exception 'Select versions of at least two different files';
    end if;

    perform pg_advisory_xact_lock(hashtextextended('combine:' || p_company_id || ':' || p_request, 0));
    perform 1 from projects where company_id=p_company_id and project_id=p_project_id for update;
    if not found then raise exception 'Project not found'; end if;

    perform 1 from project_versions
    where company_id=p_company_id and project_id=p_project_id and version_id=any(p_versions)
    order by version_id for share;
    select count(*), count(distinct source_file_id) into source_count, file_count
    from project_versions
    where company_id=p_company_id and project_id=p_project_id and version_id=any(p_versions)
      and deleted_at is null and status='final';
    if source_count<>cardinality(p_versions) or file_count<>source_count then
        raise exception 'Choose one version per file within the same project';
    end if;

    select raw_usage into previous from agent_usage_events
    where company_id=p_company_id and run_id=run_key and operation='project_estimates_combined' limit 1;
    if previous is not null then
        if previous->'source_version_ids' <> to_jsonb(p_versions) or previous->>'project_id' <> p_project_id::text then
            raise exception 'Combination request does not match';
        end if;
        return jsonb_build_object('run_id',run_key,'estimate_id',estimate_key,'created',false);
    end if;
    if p_draft#>>'{report,estimate_id}' is distinct from estimate_key then
        raise exception 'Invalid combination estimate';
    end if;

    insert into rfq_runs
    select (jsonb_populate_record(null::rfq_runs,(p_draft->'run') ||
        jsonb_build_object('company_id',p_company_id,'run_id',run_key,'created_at',now()))).*;

    for target in select * from (values
        ('rfq_detected_objects',p_draft->'detected'),
        ('rfq_estimates',jsonb_build_array(p_draft->'estimate')),
        ('rfq_object_estimates',p_draft->'objects'),
        ('rfq_estimate_lines',p_draft->'lines'),
        ('rfq_estimate_material_plans',jsonb_build_array(p_draft->'material_plan')),
        ('rfq_estimation_object_inputs',p_draft->'inputs'),
        ('rfq_estimate_pricing_overrides',p_draft->'prices'),
        ('rfq_estimate_material_norm_overrides',p_draft->'norms'),
        ('rfq_estimate_material_purchase_overrides',p_draft->'purchases')
    ) t(table_name, rows) loop
        if jsonb_typeof(target.rows) is distinct from 'array' then raise exception 'Incomplete combination draft'; end if;
        for item in select value from jsonb_array_elements(target.rows) loop
            item := item || jsonb_build_object('run_id',run_key,'estimate_id',estimate_key,'company_id',p_company_id);
            select string_agg(quote_ident(attname),',' order by attnum) into cols from pg_attribute
            where attrelid=('public.'||target.table_name)::regclass and attnum>0 and not attisdropped
              and attidentity='' and attgenerated='' and item ? attname;
            execute format('insert into public.%I (%s) select %s from jsonb_populate_record(null::public.%I,$1)',
                target.table_name,cols,cols,target.table_name) using item;
        end loop;
    end loop;

    insert into agent_usage_events(company_id,run_id,agent_name,operation,model,prompt_version,status,raw_usage,total_cost_usd)
    values
      (p_company_id,run_key,'orchestration','project_estimates_combined','deterministic','all-projects-v1','succeeded',
       jsonb_build_object('project_id',p_project_id,'source_version_ids',p_versions),0),
      (p_company_id,run_key,'orchestration','estimation_v9_parts_check','deterministic','all-projects-v1','succeeded',p_draft->'report',0);
    return jsonb_build_object('run_id',run_key,'estimate_id',estimate_key,'created',true);
end;
$$;

revoke all on function public.create_combined_project_estimate(text,uuid,uuid[],text,jsonb) from public,anon,authenticated;
grant execute on function public.create_combined_project_estimate(text,uuid,uuid[],text,jsonb) to service_role;
notify pgrst,'reload schema';
commit;
