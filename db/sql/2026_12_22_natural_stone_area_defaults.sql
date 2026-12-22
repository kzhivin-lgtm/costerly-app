-- The first area variant covers missing thickness. An explicit thickness
-- selects the nearest nominal size among these same IL positions.
-- Rates live on market_material_model_prices. Preserve legacy sheet defaults.
begin;
set local lock_timeout = '3s';
set local statement_timeout = '20s';
do $$
declare
    target record;
    family uuid;
    basis jsonb := '{"purchase_basis":"area_direct"}';
    specs jsonb;
begin
    select family_id into strict family from public.reference_material_families
    where active and family_code = 'natural_stone_slab';
    for target in
        select * from (values
          (20, 20, '45dab696-d52b-4737-8606-6d33691a62a3'::uuid),
          (30, 30, '06ba8d3e-e879-449c-bdf3-d9febfeb4def'::uuid),
          (40, 12, 'a3ff8a0c-0584-4d95-b76d-f5de22d4db67'::uuid),
          (50, 13, '7f7ac5af-c42f-467e-aa60-6918df8b93d4'::uuid)
        ) as anchors(rank_order, mm, position_id)
    loop
        if not exists (
            select 1 from public.reference_material_models m
            join public.reference_market_material_listings l using(material_model_id)
            join public.reference_market_material_legacy_mappings x using(material_model_id)
            join public.market_material_model_prices p on p.material_id = x.legacy_material_id
            where m.family_id = family and m.material_model_id = target.position_id and m.active
              and l.active and l.market_code = 'IL' and x.market_code = 'IL'
              and x.classification_status = 'mapped' and p.market_code = 'IL'
              and p.status = 'active' and p.price_scope = 'material_only'
              and p.price_typical > 0 and p.currency = 'ILS' and p.unit = 'm2'
        ) then
            raise exception 'Missing active IL area price for %', target.position_id;
        end if;
        specs := jsonb_build_object('stone_type','marble','thickness_mm',target.mm);
        insert into public.reference_material_family_default_variants
            (family_id, reference_position_id, priority, active, applicability_specifications, default_specifications)
        values (family, target.position_id, target.rank_order, true, basis, specs)
        on conflict (family_id, priority) do nothing;
        if not exists (
            select 1 from public.reference_material_family_default_variants
            where family_id = family and priority = target.rank_order and active
              and reference_position_id = target.position_id
              and applicability_specifications = basis and default_specifications = specs
        ) then
            raise exception 'Conflicting natural stone default at priority %', target.rank_order;
        end if;
    end loop;
end $$;
commit;
