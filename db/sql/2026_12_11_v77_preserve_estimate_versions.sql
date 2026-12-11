-- Preserve issued history. A fresh calculation gets a new version, while
-- metadata edits of the same calculation can retain the number.
begin;

create or replace function public.project_history_calculation(p_snapshot jsonb)
returns jsonb language sql immutable set search_path=public as $$
    select jsonb_build_object(
        'summary', p_snapshot->'summary',
        'settings', coalesce(p_snapshot#>'{proposal_source,settings}', '{}'::jsonb),
        'production_time_working_days', p_snapshot->'production_time_working_days',
        'advance_payment_percent', p_snapshot->'advance_payment_percent',
        'architectural_percent', coalesce(nullif(p_snapshot->'architectural_percent', 'null'::jsonb), '0'::jsonb),
        'rows', (
            select coalesce(jsonb_agg(jsonb_build_array(
                item->'object_key', item->'quantity', item->'self_cost_unit',
                item->'sale_price_unit', item->'sale_price_total', item->'materials'
            ) order by item->>'object_key', ord), '[]'::jsonb)
            from jsonb_array_elements(case when jsonb_typeof(p_snapshot->'rows') = 'array'
                                           then p_snapshot->'rows' else '[]'::jsonb end)
                with ordinality as rows(item, ord)
        ),
        'charges', (
            select coalesce(jsonb_agg(jsonb_build_array(
                item->'object_key', item->'quantity', item->'sale_price_unit', item->'sale_price_total'
            ) order by item->>'object_key', ord), '[]'::jsonb)
            from jsonb_array_elements(case when jsonb_typeof(p_snapshot->'project_costs') = 'array'
                                           then p_snapshot->'project_costs' else '[]'::jsonb end)
                with ordinality as charges(item, ord)
        )
    )
$$;

create or replace function public.finalize_project_estimate_v6(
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
    v_price := project_history_calculation(p_snapshot);
    select h.price_version,project_history_calculation(previous.snapshot) into v_major,v_prior_price
    from project_history_numbered h
    join project_versions previous on previous.version_id = h.version_id
    where h.company_id=p_company_id and h.project_id=v_project_id and h.file_ids=v_files and h.lineage=v_lineage
      and h.deleted_at is null and h.proposal_pdf_path is not null
      and h.version_id=v_preceding_version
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

revoke all on function public.finalize_project_estimate_v6(text,text,text,jsonb) from public,anon,authenticated;
grant execute on function public.finalize_project_estimate_v6(text,text,text,jsonb) to service_role;
notify pgrst,'reload schema';
commit;
