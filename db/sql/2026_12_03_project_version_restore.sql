-- Labor V5.10: restore issued calculations into isolated editable drafts.
-- Internal version_number remains monotonic. Presentation lineage lives in the
-- existing immutable snapshot; existing issued rows/documents are not rewritten.
begin;
create unique index if not exists project_versions_revision_identity
on public.project_versions(company_id,(snapshot->>'base_version_id'),((snapshot->>'revision_number')::integer))
where snapshot->>'base_version_id' is not null;
create or replace function public.finalize_project_estimate(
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

    if v_project_id is null then
    if v_partner_name is not null then
        insert into public.organizations(company_id, name, normalized_name, is_partner, is_client)
        values (p_company_id, v_partner_name, v_partner_normalized, true, false)
        on conflict (company_id, normalized_name) do update
        set is_partner = true, name = excluded.name, updated_at = now()
        returning organization_id into v_partner_id;
    end if;
    if v_client_name is not null then
        v_client_normalized := lower(regexp_replace(v_client_name, '\s+', ' ', 'g'));
        insert into public.organizations(company_id, name, normalized_name, is_partner, is_client)
        values (p_company_id, v_client_name, v_client_normalized, false, true)
        on conflict (company_id, normalized_name) do update
        set is_client = true, name = excluded.name, updated_at = now()
        returning organization_id into v_client_id;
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
    if v_base_version_id is not null then
        if v_source_file_id is distinct from v_root.source_file_id then
            raise exception 'A revision must retain its original source file';
        end if;
        v_major:=coalesce((v_root.snapshot->>'major_version_number')::integer,v_root.version_number);
        select coalesce(max((pv.snapshot->>'revision_number')::integer),0)+1 into v_revision
        from public.project_versions pv where pv.company_id=p_company_id and pv.project_id=v_project_id
          and pv.snapshot->>'base_version_id'=v_base_version_id::text;
    else
        select coalesce(max(coalesce((pv.snapshot->>'major_version_number')::integer,pv.version_number)),0)+1
        into v_major from public.project_versions pv
        where pv.company_id=p_company_id and pv.project_id=v_project_id
          and pv.source_file_id is not distinct from v_source_file_id;
        v_revision:=0;
    end if;
    v_display:=v_major::text || case when v_revision>0 then '.'||v_revision::text else '' end;
    select coalesce(max(pv.version_number), 0) + 1
    into v_version_number
    from public.project_versions pv where pv.project_id = v_project_id;
    -- Old runtimes keep the numbering they know during a rolling deployment.
    if p_snapshot->>'versioning_contract' is distinct from 'labor-v5.10' and v_base_version_id is null then
        v_major:=v_version_number;v_display:=v_version_number::text;
    end if;


    insert into public.project_versions(
        company_id, project_id, version_number, run_id, estimate_id,
        summary, snapshot, source_file_path, source_file_id
    ) values (
        p_company_id, v_project_id, v_version_number, p_run_id, p_estimate_id,
        coalesce(p_snapshot->'summary', '{}'::jsonb),
        p_snapshot || jsonb_build_object(
            'version_display_number',v_display,'major_version_number',v_major,
            'base_version_id',v_base_version_id,'revision_number',v_revision,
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


-- Opening a version creates a separate editable RFQ and estimate in one transaction.
-- Request identity makes retries idempotent. Existing issued rows are only read.
create or replace function public.restore_project_version(
    p_company_id text, p_version_id uuid, p_request_id text, p_previews jsonb default '{}'::jsonb
) returns jsonb language plpgsql security definer set search_path=public as $$
declare
    v_version public.project_versions%rowtype;
    v_run jsonb; v_objects jsonb; v_calc jsonb; v_rows jsonb; v_row jsonb; v_item jsonb;
    v_selected jsonb; v_refs jsonb; v_ref jsonb; v_input jsonb; v_fact jsonb;
    v_table text; v_columns text; v_new_input_id uuid;
    v_run_id text:='run_revision_'||p_request_id;
    v_estimate_id text:='run_revision_'||p_request_id||'_estimate_revision';
    v_ignored jsonb; v_prior jsonb; v_source_restore jsonb; v_parts_reference jsonb;
    v_input_id_map jsonb:='{}'::jsonb; v_parts_source jsonb;
    v_map_key text; v_map_value text; v_evidence_run text; v_evidence_cutoff timestamptz;
begin
    if p_request_id !~ '^[0-9a-f]{32}$' then raise exception 'Invalid saved version request'; end if;
    select * into v_version from public.project_versions
    where version_id=p_version_id and company_id=p_company_id;
    if v_version.version_id is null then raise exception 'Saved version is not available to this company'; end if;
    v_calc:=v_version.snapshot->'calculation';
    if jsonb_typeof(v_calc)<>'object' or jsonb_typeof(v_calc->'estimate')<>'object'
       or jsonb_array_length(coalesce(v_calc->'objects','[]'::jsonb))=0
       or jsonb_typeof(v_calc->'lines')<>'array' then
        raise exception 'This historical version has no restorable calculation snapshot';
    end if;
    if v_calc#>>'{estimate,company_id}'<>p_company_id then raise exception 'Invalid saved calculation owner'; end if;
    if not exists(select 1 from public.rfq_runs where run_id=v_version.run_id and company_id=p_company_id) then
        raise exception 'Saved File Review source is unavailable';
    end if;
    perform pg_advisory_xact_lock(hashtextextended('restore-version:'||p_request_id,0));
    select raw_usage into v_prior from public.agent_usage_events
    where company_id=p_company_id and run_id=v_run_id and operation='project_version_restore' limit 1;
    if v_prior is not null then
        if v_prior->>'version_id'<>p_version_id::text then raise exception 'Saved version request does not match'; end if;
        return v_prior||jsonb_build_object('run_id',v_run_id,'estimate_id',v_estimate_id,'created',false);
    end if;
    if exists(select 1 from public.rfq_runs where run_id=v_run_id) then raise exception 'Saved version request already exists'; end if;
    select raw_usage into v_source_restore from public.agent_usage_events
    where company_id=p_company_id and run_id=v_version.run_id and operation='project_version_restore'
    order by created_at desc limit 1;
    v_evidence_run:=coalesce(v_source_restore->>'source_evidence_run_id',v_version.run_id);
    v_evidence_cutoff:=coalesce((v_source_restore->>'source_evidence_approved_at')::timestamptz,v_version.approved_at);
    if not exists(select 1 from public.rfq_runs where run_id=v_evidence_run and company_id=p_company_id) then
        raise exception 'Saved evidence is not available to this company';
    end if;
    v_parts_source:=v_calc#>'{material_plan,plan_payload,parts_check_source}';
    select jsonb_build_object('run_id',e.run_id,'estimate_id',e.raw_usage->>'estimate_id','details',e.raw_usage)
    into v_parts_reference from public.agent_usage_events e
    where e.company_id=p_company_id and e.run_id=v_parts_source->>'run_id'
      and e.raw_usage->>'estimate_id'=v_parts_source->>'estimate_id'
      and e.operation='estimation_v9_parts_check' and e.status='succeeded'
      and e.created_at<=v_version.approved_at order by e.created_at desc limit 1;
    v_parts_reference:=coalesce(v_parts_reference,v_source_restore->'parts_reference');
    v_run:=v_version.snapshot#>'{file_review,run}';
    if jsonb_typeof(v_run) is distinct from 'object' then
        select to_jsonb(r) into v_run from public.rfq_runs r where run_id=v_version.run_id and company_id=p_company_id;
    end if;
    v_run:=v_run||coalesce(v_version.snapshot#>'{document,project}','{}'::jsonb)
            ||jsonb_build_object('run_id',v_run_id,'company_id',p_company_id,'created_at',now());
    insert into public.rfq_runs select (jsonb_populate_record(null::public.rfq_runs,v_run)).*;
    v_objects:=v_version.snapshot#>'{file_review,objects}';
    if jsonb_typeof(v_objects) is distinct from 'array' then
        select coalesce(jsonb_agg(to_jsonb(o) order by o.object_id),'[]'::jsonb) into v_objects
        from public.rfq_detected_objects o where run_id=v_version.run_id and company_id=p_company_id;
    end if;
    if exists(select 1 from jsonb_array_elements(v_calc->'objects') c
              where not exists(select 1 from jsonb_array_elements(v_objects) o where o->>'object_id'=c->>'object_id')) then
        raise exception 'A saved File Review object is unavailable';
    end if;
    v_rows:='[]'::jsonb;v_ignored:='[]'::jsonb;
    for v_row in select value from jsonb_array_elements(v_objects) loop
        select value into v_selected from jsonb_array_elements(v_calc->'objects')
        where value->>'object_id'=v_row->>'object_id' limit 1;
        if v_selected is not null then
            v_row:=v_row||jsonb_build_object('object_name',v_selected->>'object_name','quantity',v_selected->'quantity');
        else
            v_ignored:=v_ignored||jsonb_build_array(v_row->>'object_id');
        end if;
        v_refs:='[]'::jsonb;
        for v_ref in select value from jsonb_array_elements(coalesce(v_row->'evidence_page_refs','[]'::jsonb)) loop
            if p_previews ? (v_row->>'object_id') and v_ref ? 'preview_ref' then
                if strpos(p_previews->>(v_row->>'object_id'),
                          'storage://rfq-estimation-evidence/'||p_company_id||'/'||v_run_id||'/'|| (v_row->>'object_id')||'/')<>1
                   or '..'=any(string_to_array(p_previews->>(v_row->>'object_id'),'/')) then
                    raise exception 'Invalid restored preview owner';
                end if;
                v_ref:=v_ref||jsonb_build_object('preview_ref',p_previews->>(v_row->>'object_id'));
            end if;
            v_refs:=v_refs||jsonb_build_array(v_ref);
        end loop;
        v_rows:=v_rows||jsonb_build_array(v_row||jsonb_build_object('run_id',v_run_id,'company_id',p_company_id,'evidence_page_refs',v_refs));
    end loop;
    -- Exclude generated identity columns, retain every other saved field.
    for v_table,v_objects in select * from (values
        ('rfq_detected_objects',v_rows),
        ('rfq_estimates',jsonb_build_array(v_calc->'estimate')),
        ('rfq_object_estimates',v_calc->'objects'),
        ('rfq_estimate_lines',v_calc->'lines'),
        ('rfq_estimate_material_plans',case when jsonb_typeof(v_calc->'material_plan')='object' then jsonb_build_array(v_calc->'material_plan') else '[]'::jsonb end),
        ('rfq_estimate_pricing_overrides',coalesce(v_calc->'pricing_overrides','[]'::jsonb)),
        ('rfq_estimate_material_norm_overrides',coalesce(v_calc->'norm_overrides','[]'::jsonb)),
        ('rfq_estimate_material_purchase_overrides',coalesce(v_calc->'purchase_overrides','[]'::jsonb))
    ) t(table_name,rows) loop
        select string_agg(quote_ident(attname),',' order by attnum) into v_columns from pg_attribute
        where attrelid=('public.'||v_table)::regclass and attnum>0 and not attisdropped
          and attidentity='' and attgenerated='';
        for v_row in select value from jsonb_array_elements(v_objects) loop
            v_row:=v_row||jsonb_build_object('run_id',v_run_id,'estimate_id',v_estimate_id,'company_id',p_company_id);
            if v_table='rfq_estimates' then v_row:=v_row||jsonb_build_object('created_at',now(),'updated_at',now()); end if;
            execute format('insert into public.%I (%s) select %s from jsonb_populate_record(null::public.%I,$1)',v_table,v_columns,v_columns,v_table) using v_row;
        end loop;
    end loop;
    -- Immutable extractor inputs/results are replayed as of issuance, never today's model.
    for v_input in select to_jsonb(i) from public.rfq_estimation_object_inputs i
                   where i.run_id=v_version.run_id and i.company_id=p_company_id and i.created_at<=v_version.approved_at
                     and (case when jsonb_typeof(v_parts_source->'input_ids')='array' then
                            i.input_id::text in (select jsonb_array_elements_text(v_parts_source->'input_ids'))
                          else i.input_id in (select distinct on (x.object_id) x.input_id
                              from public.rfq_estimation_object_inputs x
                              where x.run_id=v_version.run_id and x.company_id=p_company_id and x.created_at<=v_version.approved_at
                              order by x.object_id,x.object_input_revision desc) end) loop
        v_new_input_id:=gen_random_uuid();
        v_input_id_map:=v_input_id_map||jsonb_build_object(v_input->>'input_id',v_new_input_id);
        v_item:=v_input||jsonb_build_object('input_id',v_new_input_id,'run_id',v_run_id,
                    'input_payload',(v_input->'input_payload')||jsonb_build_object('run_id',v_run_id));
        insert into public.rfq_estimation_object_inputs select (jsonb_populate_record(null::public.rfq_estimation_object_inputs,v_item)).*;
        for v_fact in select to_jsonb(f) from public.rfq_estimation_object_fact_results f
                      where f.input_id=(v_input->>'input_id')::uuid and f.created_at<=v_version.approved_at loop
            v_item:=v_fact||jsonb_build_object('fact_result_id',gen_random_uuid(),'input_id',v_new_input_id);
            insert into public.rfq_estimation_object_fact_results select (jsonb_populate_record(null::public.rfq_estimation_object_fact_results,v_item)).*;
        end loop;
    end loop;
    -- Compose aliases when reopening a subversion: one immutable source chain.
    for v_map_key,v_map_value in select * from jsonb_each_text(coalesce(v_source_restore->'input_id_map','{}'::jsonb)) loop
        if v_input_id_map ? v_map_value then
            v_input_id_map:=v_input_id_map||jsonb_build_object(v_map_key,v_input_id_map->>v_map_value);
        end if;
    end loop;
    if jsonb_typeof(v_parts_source)='object' then
        if exists(select 1 from jsonb_array_elements_text(v_parts_source->'input_ids') i where not v_input_id_map ? i.value) then
            raise exception 'A saved Parts Check input revision is unavailable';
        end if;
        v_parts_source:=v_parts_source||jsonb_build_object('run_id',v_run_id,'estimate_id',v_estimate_id,
            'input_ids',(select coalesce(jsonb_agg(v_input_id_map->>i.value),'[]'::jsonb)
                         from jsonb_array_elements_text(v_parts_source->'input_ids') i));
        update public.rfq_estimate_material_plans set plan_payload=jsonb_set(plan_payload,'{parts_check_source}',v_parts_source)
        where estimate_id=v_estimate_id and company_id=p_company_id;
    end if;
    v_prior:=jsonb_build_object('version_id',p_version_id,'project_id',v_version.project_id,
                               'ignored_object_ids',v_ignored,'estimation_original',v_version.snapshot#>'{document,source}',
                               'estimate_id',v_estimate_id,'parts_reference',v_parts_reference,'input_id_map',v_input_id_map,
                               'source_evidence_run_id',v_evidence_run,'source_evidence_approved_at',v_evidence_cutoff,
                               'pricing_settings',v_version.snapshot#>'{proposal_source,settings}',
                               'advance_payment_percent',v_version.snapshot->'advance_payment_percent',
                               'object_basis',(select jsonb_agg(jsonb_build_object(
                                   'object_id',o->>'object_id','quantity',o->'quantity',
                                   'self_cost_ex_vat',o->'self_cost_ex_vat','vat_amount',o->'vat_amount',
                                   'self_cost_total',o->'self_cost_total','approved',o->'approved','status',o->'status'))
                                   from jsonb_array_elements(v_calc->'objects') o),
                               'material_plan_updated_at',(select to_jsonb(m.updated_at) from public.rfq_estimate_material_plans m where m.estimate_id=v_estimate_id and m.company_id=p_company_id));
    insert into public.agent_usage_events(company_id,run_id,agent_name,operation,model,prompt_version,status,raw_usage,total_cost_usd)
    values(p_company_id,v_run_id,'orchestration','project_version_restore','deterministic','labor-v5.10','succeeded',v_prior,0);
    insert into public.agent_usage_events(company_id,run_id,agent_name,operation,model,prompt_version,status,raw_usage,total_cost_usd)
    values(p_company_id,v_run_id,'orchestration','rfq_source_original','deterministic','labor-v5.10','succeeded',v_prior,0);
    return v_prior||jsonb_build_object('run_id',v_run_id,'estimate_id',v_estimate_id,'created',true);
end;
$$;
revoke all on function public.restore_project_version(text,uuid,text,jsonb) from public,anon,authenticated;
grant execute on function public.restore_project_version(text,uuid,text,jsonb) to service_role;

notify pgrst,'reload schema';
commit;
