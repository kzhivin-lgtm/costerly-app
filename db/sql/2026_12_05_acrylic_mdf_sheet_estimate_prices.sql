-- Company and Israel estimating positions for factory-faced MDF.
-- The prices are planning allowances based on international benchmarks.
begin;
set local statement_timeout = '20s';
set local lock_timeout = '3s';

do $$
declare
    mdf_family uuid;
    material_category text;
    company_owner uuid;
    target_company constant text := '080';
    source_url constant text := 'https://www.nanabytok.sk/senosan-akrylatove-dosky/';
    source_id constant uuid := md5('wooden-heart-acrylic-sheet-estimates-2026-12-05')::uuid;
    size constant jsonb := '{"length_mm":2800,"width_mm":1300,"format_source":"estimating_allowance"}';
    stock record;
    code text;
    title text;
    specs jsonb;
    origin jsonb;
    legacy_id uuid;
    model_id uuid;
    listing_id uuid;
    item_id uuid;
    row_id uuid;
begin
    select family_id into strict mdf_family
    from public.reference_material_families where family_code = 'mdf_hdf' and active;
    select r.category_code into strict material_category
    from public.reference_materials r
    where r.material_id = (
        select lm.legacy_material_id
        from public.reference_market_material_legacy_mappings lm
        join public.reference_material_models m using (material_model_id)
        where m.material_model_code = 'gcm_v1_mdf_faced_acrylic_faced_acrylic_faced_mdf_18_mm_substrate'
          and lm.market_code = 'IL' and lm.classification_status = 'mapped'
    );
    select user_id into strict company_owner
    from public.company_members
    where company_id = target_company and role = 'owner';

    insert into public.company_price_sources (
        source_id, company_id, category, source_kind, source_name, source_url,
        document_type, document_date, currency, vat_mode, status, processing_summary,
        created_by, processed_at
    ) values (
        source_id, target_company, 'Wood Sheets', 'url', 'Acrylic MDF sheet estimating allowances',
        source_url, 'internal_estimate', date '2026-12-05', 'ILS', 'excluded', 'ready',
        '{"basis":"owner_requested_estimating_allowances","source_origin":"company_internal","price_context":"internal_cost_estimate","ready":2,"new":2,"total_rows":2,"material_types":["Wood Sheets"]}',
        company_owner, now()
    ) on conflict do nothing;
    update public.company_price_sources
    set category = 'Wood Sheets', document_type = 'internal_estimate',
        processing_summary = processing_summary ||
            '{"source_origin":"company_internal","price_context":"internal_cost_estimate","ready":2,"new":2,"material_types":["Wood Sheets"]}',
        updated_at = now()
    where company_price_sources.source_id = md5('wooden-heart-acrylic-sheet-estimates-2026-12-05')::uuid
      and company_id = target_company and category = 'Panels';

    for stock in
        select * from (values
            (1, 'one', 470, 33, 1, 'Starting allowance based on the single-faced white Senosan 1298 reference.'),
            (2, 'two', 670, 30, 5, 'Single-faced allowance plus the rounded mean premium of five matched one- and two-sided Senosan decors.')
        ) as s(row_number, sides, price, confidence, anchors, explanation)
    loop
        code := 'mdf_17_acrylic_' || stock.sides || '_sided';
        title := 'MDF 17 mm acrylic ' || stock.sides || '-sided';
        specs := jsonb_build_object(
            'board_type', 'mdf', 'surface', 'acrylic_' || stock.sides || '_sided', 'thickness', 17
        );
        origin := jsonb_build_object(
            'price_basis', 'estimating_allowance',
            'material_type', 'Wood Sheets',
            'benchmark_market', 'SK',
            'benchmark_url', source_url,
            'benchmark_date', '2026-12-05',
            'benchmark_sku', case when stock.row_number = 1 then 'Senosan 1298' else '11046 HG, 11082 MT, 1982 HG, 1982 MT, 7496 HG' end,
            'vat_included', false,
            'supplier_quote', false,
            'nominal_thickness_mm', 17,
            'length_mm', 2800,
            'width_mm', 1300
        );
        legacy_id := md5('reference-stock:' || code)::uuid;
        model_id := md5('reference-model:' || code)::uuid;
        listing_id := md5('israel-listing:' || code)::uuid;
        item_id := md5('wooden-heart-stock:' || code)::uuid;
        row_id := md5('wooden-heart-source-row:' || code)::uuid;

        insert into public.reference_materials (
            material_id, material_code, department, category_code, canonical_name, base_unit, specifications
        ) values (legacy_id, code, 'wood', material_category, title, 'sheet', specs)
        on conflict do nothing;
        insert into public.reference_material_models (
            material_model_id, family_id, material_model_code, canonical_name
        ) values (model_id, mdf_family, code, title)
        on conflict do nothing;
        insert into public.reference_material_model_attribute_values (
            material_model_id, family_id, attribute_code, attribute_value
        ) select model_id, mdf_family, key, value from jsonb_each(specs)
        on conflict do nothing;
        insert into public.reference_market_material_listings (
            market_material_listing_id, market_code, material_model_id, listing_code, canonical_market_name
        ) values (listing_id, 'IL', model_id, code, title)
        on conflict do nothing;
        insert into public.reference_market_material_legacy_mappings (
            legacy_material_id, market_code, family_id, material_model_id, market_material_listing_id,
            classification_status, classification_basis, classification_evidence
        ) values (legacy_id, 'IL', mdf_family, model_id, listing_id, 'mapped', 'staff_review', origin)
        on conflict do nothing;
        insert into public.reference_market_material_supply_formats (
            market_material_listing_id, supply_format_code, purchase_unit, purchasable_dimensions
        ) values (listing_id, 'standard_2800x1300', 'sheet', size)
        on conflict do nothing;
        insert into public.market_material_model_prices (
            material_id, market_code, catalog_version, price_low, price_typical, price_high,
            unit, currency, price_scope, pricing_method, confidence, anchor_count, formula_description,
            model_metadata, effective_from, status
        ) values (
            legacy_id, 'IL', 'israel_global_catalog_v1', stock.price, stock.price, stock.price,
            'sheet', 'ILS', 'material_only', 'modeled_fallback', stock.confidence, stock.anchors,
            stock.explanation, origin, date '2026-12-05', 'active'
        ) on conflict do nothing;
        insert into public.reference_material_family_default_variants (
            family_id, reference_position_id, default_specifications,
            applicability_specifications, priority, active
        ) values (mdf_family, model_id, '{"thickness":17}', specs - 'thickness', 33 + stock.row_number, true)
        on conflict do nothing;

        insert into public.company_material_items (
            company_material_id, company_id, category, canonical_name, normalized_name,
            preferred_unit, specifications, country_code, created_from_source_id, reference_material_id
        ) values (
            item_id, target_company, 'Wood Sheets', title, lower(title), 'sheet',
            (specs - 'thickness') || '{"material_family":"mdf_hdf","thickness_mm":17}',
            'IL', source_id, legacy_id
        ) on conflict do nothing;
        update public.company_material_items
        set category = 'Wood Sheets', updated_at = now()
        where company_material_id = item_id and company_id = target_company and category = 'Panels';
        insert into public.company_material_item_market_listing_mappings (
            company_material_id, market_material_listing_id, mapping_status, mapping_basis, mapping_evidence
        ) values (item_id, listing_id, 'matched', 'staff_review', origin)
        on conflict do nothing;
        insert into public.company_price_source_rows (
            row_id, source_id, company_id, source_row_number, raw_description,
            normalized_name, normalized_price, purchase_unit, calculation_unit, conversion_factor,
            normalized_unit, raw_vat_included, company_material_id, result_status, confidence, evidence, reference_material_id
        ) values (
            row_id, source_id, target_company, stock.row_number, stock.explanation,
            title, stock.price, 'sheet', 'sheet', 1, 'sheet', false, item_id, 'new', stock.confidence, origin, legacy_id
        ) on conflict do nothing;
        update public.company_price_source_rows
        set raw_vat_included = false, evidence = evidence || '{"material_type":"Wood Sheets"}'::jsonb
        where company_price_source_rows.row_id = md5('wooden-heart-source-row:' || code)::uuid
          and company_id = target_company and not (evidence ? 'material_type');
        insert into public.company_material_offers (
            offer_id, company_id, company_material_id, source_id, source_row_id,
            source_price, source_unit, purchase_unit, calculation_unit, conversion_factor, normalized_price,
            normalized_unit, currency, vat_included, valid_from, confidence, eligibility_confidence,
            status, price_scope, purchasable_dimensions
        ) values (
            md5('wooden-heart-estimate-offer:' || code)::uuid,
            target_company, item_id, source_id, row_id, stock.price, 'sheet', 'sheet', 'sheet', 1, stock.price,
            'sheet', 'ILS', false, date '2026-12-05', stock.confidence, 100, 'active', 'material_only', size
        ) on conflict do nothing;
    end loop;
end
$$;

commit;
