-- Owner-approved estimating price for one floating shelf mounting kit.
begin;
set local statement_timeout = '20s';
set local lock_timeout = '3s';

do $$
declare
    company constant text := '080';
    code constant text := 'floating_shelf_mounting_kit';
    title constant text := 'Floating shelf mounting kit';
    price constant numeric := 80;
    effective_date constant date := date '2026-12-05';
    source_url constant text := 'https://topirzul.co.il/קטגוריה-ראשית-1/מוט-תומך-מדף-סמוי-צף-מרחף-.html';
    specs constant jsonb := '{"model_series":"floating shelf mounting kit"}';
    basis constant jsonb := '{"price_basis":"owner_approved_estimate","vat_included":false,"supplier_quote":false,"material_type":"Hardware"}';
    source_id constant uuid := md5('wooden-heart-source:' || code)::uuid;
    item_id constant uuid := md5('wooden-heart-stock:' || code)::uuid;
    row_id constant uuid := md5('wooden-heart-source-row:' || code)::uuid;
    legacy_id constant uuid := md5('reference-stock:' || code)::uuid;
    model_id constant uuid := md5('reference-model:' || code)::uuid;
    listing_id constant uuid := md5('israel-listing:' || code)::uuid;
    family uuid;
    category_code_value text;
    company_owner uuid;
begin
    select family_id into strict family
    from public.reference_material_families where family_code = 'hardware_mounting_part' and active;
    select category_code into strict category_code_value
    from public.reference_materials where material_code = 'gcm_ca1fcddd64d98bb036065f87a19ac7a7';
    select user_id into strict company_owner
    from public.company_members where company_id = company and role = 'owner';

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
    ) values (
        legacy_id, 'IL', 'israel_global_catalog_v1', price, price, price, 'set', 'ILS',
        'retail_package', 'modeled_fallback', 55, 1, 'Owner-approved budgeting rate per complete kit.',
        basis || jsonb_build_object('benchmark_url', source_url), effective_date, 'active'
    ) on conflict do nothing;

    insert into public.company_price_sources (
        source_id, company_id, category, source_kind, source_name, source_url, document_type,
        document_date, currency, vat_mode, status, processing_summary, created_by, processed_at
    ) values (
        source_id, company, 'Hardware', 'url', title, source_url, 'internal_estimate', effective_date,
        'ILS', 'excluded', 'ready',
        '{"source_origin":"company_internal","price_context":"internal_cost_estimate","ready":1,"new":1,"total_rows":1,"material_types":["Hardware"]}',
        company_owner, now()
    ) on conflict do nothing;
    insert into public.company_material_items (
        company_material_id, company_id, category, canonical_name, normalized_name, preferred_unit,
        specifications, country_code, created_from_source_id, reference_material_id
    ) values (
        item_id, company, 'Hardware', title, lower(title), 'set',
        specs || '{"material_family":"hardware_mounting_part"}', 'IL', source_id, legacy_id
    ) on conflict do nothing;
    insert into public.company_material_item_market_listing_mappings (
        company_material_id, market_material_listing_id, mapping_status, mapping_basis, mapping_evidence
    ) values (item_id, listing_id, 'matched', 'staff_review', basis)
    on conflict do nothing;
    insert into public.company_price_source_rows (
        row_id, source_id, company_id, source_row_number, raw_description, normalized_name, normalized_price,
        purchase_unit, calculation_unit, conversion_factor, normalized_unit, raw_vat_included,
        company_material_id, result_status, confidence, evidence, reference_material_id
    ) values (
        row_id, source_id, company, 1, title, title, price, 'set', 'set', 1, 'set', false,
        item_id, 'new', 100, basis, legacy_id
    ) on conflict do nothing;
    insert into public.company_material_offers (
        offer_id, company_id, company_material_id, source_id, source_row_id, source_price, source_unit,
        purchase_unit, calculation_unit, conversion_factor, normalized_price, normalized_unit, currency,
        vat_included, valid_from, confidence, eligibility_confidence, status, price_scope, purchasable_dimensions
    ) values (
        md5('wooden-heart-estimate-offer:' || code)::uuid, company, item_id, source_id, row_id, price, 'set',
        'set', 'set', 1, price, 'set', 'ILS', false, effective_date, 100, 100, 'active', 'retail_package', '{}'
    ) on conflict do nothing;
end
$$;

commit;
