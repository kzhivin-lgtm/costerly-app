begin;

-- Only the commercial price belongs in value. No object estimate or cost row.
alter table public.rfq_estimate_pricing_overrides add column if not exists manual_item jsonb;
alter table public.rfq_estimate_pricing_overrides drop constraint if exists manual_item_v87;
alter table public.rfq_estimate_pricing_overrides add constraint manual_item_v87 check (
  (manual_item is null and object_key !~ '^manual-') or
  (manual_item is not null and object_key ~ '^manual-[0-9a-f]{32}$'
   and field = 'sale_price_unit' and value between 0 and 999999999
   and jsonb_typeof(manual_item) = 'object'
   and manual_item ?& array['name','materials','quantity']
   and jsonb_typeof(manual_item->'name') = 'string'
   and length(btrim(manual_item->>'name')) between 1 and 120
   and jsonb_typeof(manual_item->'materials') = 'string'
   and length(manual_item->>'materials') <= 500
   and jsonb_typeof(manual_item->'quantity') = 'number'
   and manual_item->>'quantity' ~ '^[1-9][0-9]{0,4}$')
);

-- Create the estimate with exactly the reviewed objects in one transaction.
-- The caller verifies platform access and the source before this service-only call.
create or replace function public.start_project_recalculation_v87(
  p_company_id text, p_run_id text, p_source text, p_target text, p_objects jsonb
) returns text language plpgsql security invoker set search_path = public, pg_temp as $$
begin
  perform pg_advisory_xact_lock(hashtextextended('recalculate:' || p_company_id || ':' || p_run_id,0));
  if not exists (select 1 from rfq_estimates e where e.company_id=p_company_id
     and e.run_id=p_run_id and e.estimate_id=p_source)
     or p_target=p_source or strpos(p_target,p_run_id || '_estimate_')<>1
     or jsonb_typeof(p_objects) is distinct from 'array' or jsonb_array_length(p_objects)=0 then
    raise exception 'Invalid source estimate';
  end if;
  if exists (select 1 from rfq_object_estimates o where o.company_id=p_company_id
        and o.run_id=p_run_id and o.status in ('pending','running')
        and o.estimate_id=(select e.estimate_id from rfq_estimates e where e.company_id=p_company_id
           and e.run_id=p_run_id order by created_at desc limit 1)
        and o.created_at > now()-interval '30 minutes') then
    raise exception 'Calculation already in progress';
  end if;
  if (select count(*) from rfq_object_estimates where estimate_id=p_source) <> jsonb_array_length(p_objects)
     or exists (select 1 from jsonb_array_elements(p_objects) d where not exists (
       select 1 from rfq_object_estimates o where o.company_id=p_company_id and o.run_id=p_run_id
       and o.estimate_id=p_source and o.object_id=d->>'object_id'
       and o.status in ('completed','review_required','failed'))) then
    raise exception 'Reviewed object mismatch';
  end if;
  insert into rfq_estimates(estimate_id,run_id,company_id,status)
    values (p_target,p_run_id,p_company_id,'pending');
  insert into rfq_object_estimates(estimate_id,run_id,company_id,object_id,object_name,quantity,status)
    select p_target,p_run_id,p_company_id,d.object_id,d.object_name,d.quantity,'pending'
    from jsonb_to_recordset(p_objects) as d(object_id text,object_name text,quantity numeric);
  return p_target;
end $$;
revoke all on function public.start_project_recalculation_v87(text,text,text,text,jsonb) from public, anon, authenticated;
grant execute on function public.start_project_recalculation_v87(text,text,text,text,jsonb) to service_role;

commit;
