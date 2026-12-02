-- Labor V5.5 refinement, work3.17.4.10. Additive, read-only editor catalog.
begin;
create table if not exists public.reference_sheet_replacement_rules (
 source_family_code text not null references public.reference_material_families(family_code),
 purpose text not null check (purpose in ('sheet','back')),
 target_choice text not null check (target_choice in ('ldsp','mdf','veneered_mdf','plywood','veneered_mdf_oil','plywood_oil')),
 structural_threshold_mm numeric not null default 12,
 structural_minimum_mm numeric not null default 12,
 active boolean not null default true,
 primary key(source_family_code,purpose,target_choice)
);
insert into public.reference_sheet_replacement_rules(source_family_code,purpose,target_choice)
select family_code,purpose,choice from public.reference_material_families
cross join (values('sheet'),('back')) p(purpose)
cross join (values('ldsp'),('mdf'),('veneered_mdf'),('plywood'),('veneered_mdf_oil'),('plywood_oil')) t(choice)
where family_code in ('mdf_hdf','faced_mdf','particleboard','melamine_faced_particleboard','plywood','plywood_special','fibreboard_hardboard')
and (purpose='sheet' or choice in ('mdf','plywood'))
on conflict do nothing;
alter table public.reference_sheet_replacement_rules enable row level security;
revoke all on public.reference_sheet_replacement_rules from public,anon,authenticated;
grant select,insert,update,delete on public.reference_sheet_replacement_rules to service_role;

create or replace function public.get_sheet_editor_catalog(p_company_id text)
returns jsonb language plpgsql stable security definer set search_path=public
as $$
declare result jsonb;
begin
 if auth.role() is distinct from 'service_role' then raise exception 'Sheet catalog requires the owning server'; end if;
 if not exists(select 1 from public.companies where company_id=p_company_id) then raise exception 'Company is not available'; end if;
 with families as materialized (
  select * from public.reference_material_families where active and family_code in
  ('mdf_hdf','faced_mdf','particleboard','melamine_faced_particleboard','plywood','plywood_special','fibreboard_hardboard')
 ), models as materialized (
  select m.*,f.family_code from public.reference_material_models m join families f using(family_id) where m.active
 ), listings as materialized (
  select l.* from public.reference_market_material_listings l join models m using(material_model_id)
  where l.active and l.market_code='IL'
 ), specs as (
  select a.material_model_id,jsonb_object_agg(a.attribute_code,a.attribute_value) value
  from public.reference_material_model_attribute_values a join models m using(material_model_id) group by a.material_model_id
 ), prices as (
  select map.material_model_id,jsonb_agg(to_jsonb(p)) value
  from public.reference_market_material_legacy_mappings map
  join listings l using(material_model_id)
  join public.market_material_model_prices p on p.material_id=map.legacy_material_id
  where map.market_code='IL' and map.classification_status='mapped' and p.market_code='IL' and p.status='active'
  group by map.material_model_id
 ), formats as (
  select f.market_material_listing_id,jsonb_agg(to_jsonb(f)) value
  from public.reference_market_material_supply_formats f join listings l using(market_material_listing_id)
  where f.active group by f.market_material_listing_id
 ), items as materialized (
  select * from public.company_material_items where company_id=p_company_id
  and specifications->>'material_family' in(select family_code from families)
 )
 select jsonb_build_object('company_id',p_company_id,
  'rules',(select coalesce(jsonb_agg(to_jsonb(r)),'[]') from public.reference_sheet_replacement_rules r where r.active),
  'catalogs',jsonb_build_object(
   'material_families',(select coalesce(jsonb_agg(to_jsonb(f)),'[]') from families f),
   'items',(select coalesce(jsonb_agg(to_jsonb(i)),'[]') from items i),
   'offers',(select coalesce(jsonb_agg(to_jsonb(o)),'[]') from public.company_material_offers o
             where o.company_id=p_company_id and o.company_material_id in(select company_material_id from items)),
   'material_pricing_policies',(select coalesce(jsonb_agg(to_jsonb(p)),'[]') from public.reference_material_family_pricing_policies p
                               where p.active and p.family_id in(select family_id from families)),
   'material_default_variants',(select coalesce(jsonb_agg(to_jsonb(d)),'[]') from public.reference_material_family_default_variants d
                               where d.active and d.family_id in(select family_id from families)),
   'reference_positions',(select coalesce(jsonb_agg(jsonb_build_object(
    'reference_position_id',m.material_model_id,'family_id',m.family_id,'family_code',m.family_code,
    'canonical_name',m.canonical_name,'specifications',coalesce(s.value,'{}'),
    'prices',coalesce(p.value,'[]'),'supply_formats',coalesce(f.value,'[]'))),'[]')
    from models m join listings l using(material_model_id)
    left join specs s using(material_model_id) left join prices p using(material_model_id)
    left join formats f using(market_material_listing_id)))) into result;
 return result||jsonb_build_object('revision',md5(result::text));
end $$;
revoke all on function public.get_sheet_editor_catalog(text) from public,anon,authenticated;
grant execute on function public.get_sheet_editor_catalog(text) to service_role;
notify pgrst,'reload schema';
commit;
