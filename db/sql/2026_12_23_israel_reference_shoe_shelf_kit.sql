-- Owner-approved budgeting rate for a pull-out shoe shelf kit including its runners in the Israel Reference catalog.
begin;
set local statement_timeout = '20s';
set local lock_timeout = '3s';

do $$
declare
    code constant text := 'pull_out_shoe_shelf_kit';
    title constant text := 'Pull-out shoe shelf kit';
    specs constant jsonb := '{"model_series":"pull-out shoe shelf kit"}';
    basis constant jsonb := '{"price_basis":"owner_approved_estimate","vat_included":false,"supplier_quote":false,"material_type":"Hardware","includes_slides":true}';
    legacy_id constant uuid := md5('reference-stock:' || code)::uuid;
    model_id constant uuid := md5('reference-model:' || code)::uuid;
    listing_id constant uuid := md5('israel-listing:' || code)::uuid;
    family uuid;
    category_code_value text;
begin
    select family_id into strict family
    from public.reference_material_families where family_code = 'hardware_storage_system' and active;
    select category_code into strict category_code_value
    from public.reference_materials where material_code = 'coat_hook';

    insert into public.reference_materials (
        material_id, material_code, department, category_code, canonical_name, base_unit, specifications
    ) values (legacy_id, code, 'hardware', category_code_value, title, 'set', specs)
    on conflict do nothing;
    insert into public.reference_material_models (material_model_id, family_id, material_model_code, canonical_name)
    values (model_id, family, code, title)
    on conflict do nothing;
    insert into public.reference_material_model_attribute_values (
        material_model_id, family_id, attribute_code, attribute_value
    ) select model_id, family, key, value from jsonb_each(specs)
    on conflict do nothing;
    insert into public.reference_market_material_listings (
        market_material_listing_id, market_code, material_model_id, listing_code, canonical_market_name
    ) values (listing_id, 'IL', model_id, code, title)
    on conflict do nothing;
    insert into public.reference_market_material_legacy_mappings (
        legacy_material_id, market_code, family_id, material_model_id, market_material_listing_id,
        classification_status, classification_basis, classification_evidence
    ) values (legacy_id, 'IL', family, model_id, listing_id, 'mapped', 'staff_review', basis)
    on conflict do nothing;
    insert into public.market_material_model_prices (
        material_id, market_code, catalog_version, price_low, price_typical, price_high,
        unit, currency, price_scope, pricing_method, confidence, anchor_count, formula_description,
        model_metadata, effective_from, status
    ) select
        legacy_id, 'IL', 'israel_global_catalog_v1', 300, 300, 300, 'set', 'ILS', 'retail_package',
        'modeled_fallback', 55, 1, 'Owner-approved budgeting rate per pull-out shoe shelf kit including runners.',
        basis, date '2026-12-23', 'active'
    where not exists (
        select 1 from public.market_material_model_prices
        where material_id = legacy_id and market_code = 'IL'
    ) on conflict do nothing;
end
$$;

commit;
