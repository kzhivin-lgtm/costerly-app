-- All Projects V5. Old proposals keep their immutable snapshot and file URL.
begin;

create or replace function public.project_history_file_ids(p_file uuid, p_plan jsonb)
returns uuid[] language sql immutable set search_path=public as $$
    select case when p_file is not null then array[p_file] else coalesce((
        select array_agg(distinct (part->>'source_file_id')::uuid order by (part->>'source_file_id')::uuid)
        from jsonb_each(case when jsonb_typeof(p_plan#>'{combined_estimate,objects}')='object'
                             then p_plan#>'{combined_estimate,objects}' else '{}'::jsonb end) as source(key,part)
        where nullif(part->>'source_file_id','') is not null
    ), array[]::uuid[]) end
$$;

-- The existing price display uses round-to-even for whole shekels.
create or replace function public.project_history_shekels(p_amount numeric)
returns numeric language sql immutable strict as $$
    select case when abs(p_amount - trunc(p_amount)) = 0.5 and mod(abs(trunc(p_amount)),2) = 0
                then trunc(p_amount) else round(p_amount) end
$$;

create or replace function public.project_history_price(p_summary jsonb, p_snapshot jsonb)
returns jsonb language sql immutable set search_path=public as $$
    select jsonb_build_array(project_history_shekels((p_summary->>'total')::numeric),
        project_history_shekels((p_summary->>'project_price')::numeric),
        project_history_shekels((p_summary->>'vat')::numeric),
        (select coalesce(jsonb_agg(jsonb_build_array(
             project_history_shekels((item->>'sale_price_unit')::numeric),
             project_history_shekels((item->>'sale_price_total')::numeric)) order by ord), '[]'::jsonb)
         from jsonb_array_elements(case when jsonb_typeof(p_snapshot->'rows')='array' then p_snapshot->'rows' else '[]'::jsonb end) with ordinality as r(item,ord)),
        (select coalesce(jsonb_agg(jsonb_build_array(item->>'object_key',
             project_history_shekels((item->>'sale_price_unit')::numeric)) order by item->>'object_key'), '[]'::jsonb)
         from jsonb_array_elements(case when jsonb_typeof(p_snapshot->'project_costs')='array' then p_snapshot->'project_costs' else '[]'::jsonb end) as r(item)))
$$;

create or replace view public.project_history_numbered with (security_invoker=true) as
with sources as (
    select version_id, company_id, project_id, estimate_id, version_number, deleted_at, proposal_pdf_path,
           project_history_file_ids(source_file_id,snapshot#>'{calculation,material_plan,plan_payload}') as file_ids,
           coalesce(snapshot->>'price_history_lineage',snapshot->>'base_version_id',version_id::text) as fallback_lineage,
           (snapshot->>'price_history_version')::integer as saved_price_version,
           project_history_price(summary,snapshot) as price
    from project_versions where status='final'
), grouped as (
    select *, case when cardinality(file_ids)=0 then fallback_lineage else '' end as lineage
    from sources
), legacy_changes as (
    select *, price is distinct from lag(price) over (
        partition by company_id,project_id,file_ids,lineage order by version_number
    ) as new_price
    from grouped where saved_price_version is null
), legacy_numbered as (
    select version_id, sum(new_price::integer) over (
        partition by company_id,project_id,file_ids,lineage order by version_number rows unbounded preceding
    )::integer as price_version
    from legacy_changes
)
select g.version_id,g.company_id,g.project_id,g.estimate_id,g.version_number,g.deleted_at,g.proposal_pdf_path,
       g.file_ids,g.lineage,g.price,coalesce(g.saved_price_version,l.price_version) as price_version
from grouped g left join legacy_numbered l using(version_id);

create or replace view public.project_history_visible with (security_invoker=true) as
with issued as (
    select *, row_number() over (
        partition by company_id,project_id,file_ids,lineage,price_version order by version_number desc
    ) as position
    from project_history_numbered where proposal_pdf_path is not null
)
select v.*, issued.file_ids, issued.price_version
from issued join project_versions v using(version_id)
where issued.position=1 and issued.deleted_at is null;

-- Recover client labels previously frozen on proposals without a project link.
create or replace view public.project_history_projects with (security_invoker=true) as
select p.*, coalesce(o.name, previous.client_name) as client_name
from projects p
left join organizations o on o.company_id=p.company_id and o.organization_id=p.client_organization_id
left join lateral (
    select trim(coalesce(v.snapshot#>>'{document,project,client}',v.snapshot->>'client')) as client_name
    from project_versions v
    where o.organization_id is null and v.company_id=p.company_id and v.project_id=p.project_id
      and v.status='final' and v.deleted_at is null and v.proposal_pdf_path is not null
      and coalesce(lower(trim(coalesce(v.snapshot#>>'{document,project,client}',v.snapshot->>'client'))),'')
          not in ('','unknown','none','null','-','—')
    order by v.version_number desc limit 1
) previous on true;

revoke all on public.project_history_numbered,public.project_history_visible,public.project_history_projects from public,anon,authenticated;
grant select on public.project_history_numbered,public.project_history_visible,public.project_history_projects to service_role;

create or replace function public.finalize_project_estimate_v5(
    p_company_id text,
    p_run_id text,
    p_estimate_id text,
    p_snapshot jsonb
) returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
    v_project_name text;
    v_partner_name text;
    v_client_name text;
    v_project_normalized text;
    v_partner_normalized text;
    v_client_normalized text;
    v_partner_id uuid;
    v_client_id uuid;
    v_project_id uuid;
    v_version_id uuid;
    v_version_number integer;
    v_request_id text;
    v_source_path text;
    v_source_hash text;
    v_source_file_id uuid;
    v_target_project_id uuid;
    v_restore jsonb;
    v_origin public.project_versions%rowtype;
    v_root public.project_versions%rowtype;
    v_major integer;
    v_revision integer;
    v_display text;
    v_base_version_id uuid;
    v_files uuid[];
    v_prior_price jsonb;
    v_price jsonb;
    v_lineage text := '';
    v_preceding_version uuid;
begin
    if not exists (
        select 1 from public.rfq_runs r
        where r.run_id = p_run_id and r.company_id = p_company_id
    ) or not exists (
        select 1 from public.rfq_estimates e
        where e.estimate_id = p_estimate_id
          and e.run_id = p_run_id
          and e.company_id = p_company_id
    ) then
        raise exception 'RFQ or estimate is not available to this company';
    end if;

    if exists (
        select 1 from public.rfq_object_estimates o
        where o.estimate_id = p_estimate_id
          and (not o.approved or o.status not in ('completed', 'review_required')
               or o.self_cost_ex_vat is null)
    ) or not exists (
        select 1 from public.rfq_object_estimates o where o.estimate_id = p_estimate_id
    ) then
        raise exception 'Every object must be priced and approved before Final Approval';
    end if;

    select trim(r.project_name), trim(r.design_partner), trim(r.client)
    into v_project_name, v_partner_name, v_client_name
    from public.rfq_runs r where r.run_id = p_run_id;

    -- Missing presentation metadata stays NULL, never a fabricated entity.
    if coalesce(lower(v_project_name), '') in ('', 'unknown', 'none', 'null', '-', '—') then
        v_project_name := null;
    end if;
    if coalesce(lower(v_partner_name), '') in ('', 'unknown', 'none', 'null', '-', '—') then
        v_partner_name := null;
    end if;
    if coalesce(lower(v_client_name), '') in ('', 'unknown', 'none', 'null', '-', '—') then
        v_client_name := null;
    end if;
    if p_snapshot is null or jsonb_typeof(p_snapshot) <> 'object' then
        raise exception 'Final Approval snapshot is required';
    end if;
    v_source_path := p_snapshot#>>'{document,source,storage_ref}';
    v_target_project_id := nullif(p_snapshot->>'target_project_id','')::uuid;
    if v_target_project_id is not null and not exists (
        select 1 from public.projects p where p.project_id=v_target_project_id and p.company_id=p_company_id
    ) then
        raise exception 'Project is not available to this company';
    end if;
    v_source_hash := p_snapshot#>>'{document,source,content_sha256}';
    -- A restored draft is permanently attached to the selected issued version.
    select raw_usage into v_restore from public.agent_usage_events
    where company_id=p_company_id and run_id=p_run_id and operation='project_version_restore'
    order by created_at desc limit 1;
    if v_restore is not null then
        select * into v_origin from public.project_versions
        where version_id=(v_restore->>'version_id')::uuid and company_id=p_company_id;
        if v_origin.version_id is null then raise exception 'Saved version is not available to this company'; end if;
        v_base_version_id:=coalesce((v_origin.snapshot->>'base_version_id')::uuid,v_origin.version_id);
        select * into v_root from public.project_versions
        where version_id=v_base_version_id and company_id=p_company_id and project_id=v_origin.project_id;
        if v_root.version_id is null or v_root.source_file_id is distinct from v_origin.source_file_id then
            raise exception 'Invalid saved version lineage';
        end if;
        if v_target_project_id is not null and v_target_project_id<>v_root.project_id then
            raise exception 'A restored calculation cannot be moved to another project';
        end if;
        v_target_project_id:=v_root.project_id;
    end if;

    if v_source_path is not null and (
        strpos(v_source_path, 'storage://rfq-estimation-originals/' || p_company_id || '/') <> 1
        or '..' = any(string_to_array(v_source_path, '/'))
    ) then
        raise exception 'Proposal source does not belong to this company';
    end if;
    if v_source_path is not null and (
        coalesce(v_source_hash,'') !~ '^[0-9a-f]{64}$'
        or coalesce((p_snapshot#>>'{document,source,size_bytes}')::bigint,0) <= 0
        or coalesce(p_snapshot#>>'{document,source,mime_type}','') = ''
    ) then
        raise exception 'Invalid proposal source identity';
    end if;

    v_project_normalized := lower(regexp_replace(v_project_name, '\s+', ' ', 'g'));
    v_partner_normalized := lower(regexp_replace(v_partner_name, '\s+', ' ', 'g'));

    v_request_id := nullif(p_snapshot->>'proposal_request_id', '');
    if v_request_id is not null and v_request_id !~ '^[0-9a-f]{32}$' then
        raise exception 'Invalid proposal revision request';
    end if;
    -- Serialize a draft even when its presentation name/partner has changed.
    perform pg_advisory_xact_lock(hashtextextended('proposal-estimate:' || p_company_id || ':' || p_estimate_id, 0));

    -- Serialize creation by logical project, or by RFQ for unnamed projects.
    -- NULL values cannot rely on the legacy named-project unique constraint.
    perform pg_advisory_xact_lock(hashtextextended(
        'proposal:' || p_company_id || ':' || coalesce(v_partner_normalized, '') || ':' ||
        case when v_project_normalized is null then 'rfq:' || p_run_id
             else 'name:' || v_project_normalized end, 0));

    -- Retry returns the original association before creating any new entities.
    select pv.project_id, pv.version_id, pv.version_number, p.partner_organization_id, pv.source_file_id,
           coalesce(pv.snapshot->>'version_display_number',pv.version_number::text)
    into v_project_id, v_version_id, v_version_number, v_partner_id, v_source_file_id, v_display
    from public.project_versions pv
    join public.projects p on p.project_id = pv.project_id and p.company_id = pv.company_id
    where pv.company_id = p_company_id and pv.estimate_id = p_estimate_id
      and (v_request_id is null or pv.snapshot->>'proposal_request_id' = v_request_id)
    order by pv.version_number desc limit 1;
    if v_version_id is not null then
        if v_target_project_id is not null and v_target_project_id<>v_project_id then
            raise exception 'An issued estimate cannot be moved to another project';
        end if;
        return jsonb_build_object(
            'organization_id', v_partner_id, 'project_id', v_project_id,
            'version_id', v_version_id, 'version_number', v_version_number,
            'source_file_id', v_source_file_id, 'version_display_number',v_display, 'created', false);
    end if;

    -- New revisions of this estimate retain its stable project association.
    select pv.project_id, p.partner_organization_id into v_project_id, v_partner_id
    from public.project_versions pv
    join public.projects p on p.project_id = pv.project_id and p.company_id = pv.company_id
    where pv.company_id = p_company_id and pv.estimate_id = p_estimate_id
    order by pv.version_number desc limit 1;
    if v_project_id is not null and v_target_project_id is not null and v_target_project_id<>v_project_id then
        raise exception 'An issued estimate cannot be moved to another project';
    end if;
    if v_project_id is null and v_target_project_id is not null then
        v_project_id := v_target_project_id;
        select partner_organization_id into v_partner_id from public.projects where project_id=v_project_id and company_id=p_company_id;
    end if;

    if v_client_name is not null then
        v_client_normalized := lower(regexp_replace(v_client_name, '\s+', ' ', 'g'));
        insert into public.organizations(company_id,name,normalized_name,is_partner,is_client)
        values (p_company_id,v_client_name,v_client_normalized,false,true)
        on conflict (company_id,normalized_name) do update
        set is_client=true, updated_at=now()
        returning organization_id,name into v_client_id,v_client_name;
    end if;
    if v_project_id is null then
        if v_partner_name is not null then
            insert into public.organizations(company_id, name, normalized_name, is_partner, is_client)
            values (p_company_id, v_partner_name, v_partner_normalized, true, false)
            on conflict (company_id, normalized_name) do update
            set is_partner = true, name = excluded.name, updated_at = now()
            returning organization_id into v_partner_id;
        end if;
        select p.project_id into v_project_id
        from public.projects p
        where p.company_id = p_company_id
          and p.partner_organization_id is not distinct from v_partner_id
          and p.normalized_name is not distinct from v_project_normalized
          and (v_project_normalized is not null or exists (
              select 1 from public.project_versions pv
              where pv.project_id = p.project_id and pv.company_id = p_company_id and pv.run_id = p_run_id))
        order by p.created_at limit 1 for update;
        if v_project_id is null then
            insert into public.projects(company_id, partner_organization_id, client_organization_id, name, normalized_name)
            values (p_company_id, v_partner_id, v_client_id, v_project_name, v_project_normalized)
            returning project_id into v_project_id;
        else
            update public.projects
            set client_organization_id = coalesce(v_client_id, client_organization_id),
                name = v_project_name, updated_at = now()
            where project_id = v_project_id and company_id = p_company_id;
        end if;

    end if;

    perform pg_advisory_xact_lock(hashtextextended(v_project_id::text, 0));
    if v_source_path is not null then
        insert into public.project_files(company_id,project_id,content_sha256,source_file_path,file_name,mime_type,size_bytes)
        values (p_company_id,v_project_id,v_source_hash,v_source_path,
                p_snapshot#>>'{document,source,file_name}',p_snapshot#>>'{document,source,mime_type}',
                (p_snapshot#>>'{document,source,size_bytes}')::bigint)
        on conflict (project_id,content_sha256) do nothing;
        select file_id into v_source_file_id from public.project_files
        where project_id=v_project_id and company_id=p_company_id and content_sha256=v_source_hash;
    end if;
    if v_base_version_id is not null and v_source_file_id is distinct from v_root.source_file_id then
        raise exception 'A revision must retain its original source file';
    end if;
    select project_history_file_ids(v_source_file_id,m.plan_payload) into v_files
    from (select 1) seed left join rfq_estimate_material_plans m
      on m.estimate_id=p_estimate_id and m.company_id=p_company_id;
    select v.version_id into v_preceding_version
    from project_versions v
    where v.company_id=p_company_id and v.project_id=v_project_id and v.estimate_id=p_estimate_id
    order by v.version_number desc limit 1;
    v_preceding_version := coalesce(v_preceding_version,v_origin.version_id);
    if cardinality(v_files)=0 then
        select h.lineage into v_lineage from project_history_numbered h where h.version_id=v_preceding_version;
        v_lineage := coalesce(v_lineage,p_estimate_id);
    end if;
    v_price := project_history_price(p_snapshot->'summary',p_snapshot);
    select h.price_version,h.price into v_major,v_prior_price
    from project_history_numbered h
    where h.company_id=p_company_id and h.project_id=v_project_id and h.file_ids=v_files and h.lineage=v_lineage
      and h.deleted_at is null and h.proposal_pdf_path is not null
      and (v_preceding_version is null or h.version_id=v_preceding_version)
    order by h.version_number desc limit 1;
    if v_major is null or v_prior_price is distinct from v_price then
        select coalesce(max(h.price_version),0)+1 into v_major
        from project_history_numbered h
        where h.company_id=p_company_id and h.project_id=v_project_id and h.file_ids=v_files and h.lineage=v_lineage;
    end if;
    v_display:=v_major::text;
    v_revision:=0;
    if v_client_id is not null then
        update projects set client_organization_id=v_client_id
        where company_id=p_company_id and project_id=v_project_id
          and client_organization_id is distinct from v_client_id;
    else
        select p.client_name into v_client_name from project_history_projects p
        where p.company_id=p_company_id and p.project_id=v_project_id;
    end if;
    if v_client_name is not null then
        p_snapshot := p_snapshot || jsonb_build_object('client',v_client_name);
        if jsonb_typeof(p_snapshot#>'{document,project}')='object' then
            p_snapshot := jsonb_set(p_snapshot,'{document,project,client}',to_jsonb(v_client_name));
        end if;
    end if;
    select coalesce(max(pv.version_number),0)+1 into v_version_number
    from project_versions pv where pv.project_id=v_project_id;

    insert into public.project_versions(
        company_id, project_id, version_number, run_id, estimate_id,
        summary, snapshot, source_file_path, source_file_id
    ) values (
        p_company_id, v_project_id, v_version_number, p_run_id, p_estimate_id,
        coalesce(p_snapshot->'summary', '{}'::jsonb),
        p_snapshot || jsonb_build_object(
            'version_display_number',v_display,'major_version_number',v_major,
            'base_version_id',null,'revision_number',v_revision,
            'price_history_version',v_major,'price_history_lineage',v_lineage,
            'file_review',jsonb_build_object(
                'run',(select to_jsonb(r) from public.rfq_runs r where r.run_id=p_run_id and r.company_id=p_company_id),
                'objects',(select coalesce(jsonb_agg(to_jsonb(o) order by o.object_id),'[]'::jsonb)
                           from public.rfq_detected_objects o where o.run_id=p_run_id and o.company_id=p_company_id)),
            'calculation',jsonb_build_object(
            'estimate',(select to_jsonb(e) from public.rfq_estimates e where e.estimate_id=p_estimate_id and e.company_id=p_company_id),
            'objects',(select coalesce(jsonb_agg(to_jsonb(o)), '[]'::jsonb) from public.rfq_object_estimates o where o.estimate_id=p_estimate_id),
            'lines',(select coalesce(jsonb_agg(to_jsonb(l) order by l.line_id), '[]'::jsonb) from public.rfq_estimate_lines l where l.estimate_id=p_estimate_id and l.company_id=p_company_id),
            'material_plan',(select to_jsonb(m) from public.rfq_estimate_material_plans m where m.estimate_id=p_estimate_id and m.company_id=p_company_id),
            'pricing_overrides',(select coalesce(jsonb_agg(to_jsonb(p)), '[]'::jsonb) from public.rfq_estimate_pricing_overrides p where p.estimate_id=p_estimate_id),
            'norm_overrides',(select coalesce(jsonb_agg(to_jsonb(n)), '[]'::jsonb) from public.rfq_estimate_material_norm_overrides n where n.estimate_id=p_estimate_id and n.company_id=p_company_id),
            'purchase_overrides',(select coalesce(jsonb_agg(to_jsonb(b)), '[]'::jsonb) from public.rfq_estimate_material_purchase_overrides b where b.estimate_id=p_estimate_id and b.company_id=p_company_id)
        )), v_source_path, v_source_file_id
    ) returning version_id into v_version_id;
    update public.projects set updated_at=now() where project_id=v_project_id and company_id=p_company_id;

    return jsonb_build_object(
        'organization_id', v_partner_id,
        'project_id', v_project_id,
        'version_id', v_version_id,
        'version_number', v_version_number,
        'source_file_id', v_source_file_id,
        'version_display_number',v_display,
        'created', true
    );
end;
$$;


create or replace function public.create_combined_project_estimate_v5(
    p_company_id text, p_project_id uuid, p_versions uuid[], p_request text, p_draft jsonb
) returns jsonb language plpgsql security definer set search_path=public as $$
declare
    run_key text := 'run_combined_' || p_request;
    estimate_key text := run_key || '_estimate';
    previous jsonb;
    source_count integer;
    source_files uuid[];
    unique_files uuid[];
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
    select count(*) into source_count from project_history_visible
    where company_id=p_company_id and project_id=p_project_id and version_id=any(p_versions)
      and cardinality(file_ids)>0;
    if source_count<>cardinality(p_versions) then
        raise exception 'Choose available estimates within the same project';
    end if;
    select array_agg(file order by file),array_agg(distinct file order by file)
    into source_files,unique_files
    from project_history_visible v cross join lateral unnest(v.file_ids) as sources(file)
    where v.company_id=p_company_id and v.project_id=p_project_id and v.version_id=any(p_versions);
    if cardinality(source_files)<>cardinality(unique_files) then
        raise exception 'Choose estimates with different source files';
    end if;

    select raw_usage into previous from agent_usage_events
    where company_id=p_company_id and run_id=run_key and operation='project_estimates_combined' limit 1;
    if previous is not null then
        if previous->'source_version_ids' <> to_jsonb(p_versions) or previous->>'project_id' <> p_project_id::text then
            raise exception 'Combination request does not match';
        end if;
        return jsonb_build_object('run_id',run_key,'estimate_id',estimate_key,'created',false);
    end if;
    if exists (
        select 1 from project_history_visible h
        where h.company_id=p_company_id and h.project_id=p_project_id and h.file_ids=unique_files
    ) then raise exception 'These files have already been combined'; end if;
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

revoke all on function public.create_combined_project_estimate_v5(text,uuid,uuid[],text,jsonb) from public,anon,authenticated;
grant execute on function public.create_combined_project_estimate_v5(text,uuid,uuid[],text,jsonb) to service_role;
revoke all on function public.finalize_project_estimate_v5(text,text,text,jsonb) from public,anon,authenticated;
grant execute on function public.finalize_project_estimate_v5(text,text,text,jsonb) to service_role;
notify pgrst,'reload schema';
commit;
