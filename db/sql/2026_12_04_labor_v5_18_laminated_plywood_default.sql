-- Labor V5.18, owner-approved Israel panel standard and exact supplier anchor.
-- Raw source, existing offers, issued estimates and unrelated positions remain intact.
begin;
set local statement_timeout='20s';
set local lock_timeout='3s';
do $$ begin
 if not exists(select 1 from public.company_price_source_rows where row_id='14881f83-2796-4350-886e-fedd02414c56' and company_id='080'
   and raw_description='טווין 17 ממ 2* דימנוד' and raw_price=110 and normalized_price=110 and normalized_unit='sheet' and raw_vat_included=false)
 or not exists(select 1 from public.company_material_offers where offer_id='36e23c6e-be2d-4ff7-b26e-c200be78ea19'
   and company_material_id='93990486-4d71-4dc1-a7b5-a5f9e8bd3988' and company_id='080' and normalized_price=110 and currency='ILS'
   and purchase_unit='sheet' and vat_included=false and purchasable_dimensions->>'length_mm'='2440' and purchasable_dimensions->>'width_mm'='1220')
 then raise exception 'V5.18 supplier anchor differs from approved source';end if;
 if not exists(select 1 from public.reference_material_models where material_model_id='c29f41cb-7386-4acd-a150-63e06d469c1c'
  and family_id='4c387030-bd83-44a9-917d-0e306ff46cd7' and active)
 then raise exception 'V5.18 laminated reference is unavailable';end if;
end $$;
update public.company_material_items set canonical_name='Laminated plywood 17 mm two-sided',
 normalized_name='["plywood","17","","","","","","twin",""]',specifications=(specifications-'brand'-'brand_basis'-'finish')||'{"surface":"laminated_two_sided"}'::jsonb,updated_at=now()
where company_material_id='93990486-4d71-4dc1-a7b5-a5f9e8bd3988' and company_id='080';
update public.company_price_source_rows set normalized_name='Laminated plywood 17 mm two-sided',
 evidence=jsonb_set(evidence,'{identity_attributes}',(evidence->'identity_attributes')||'{"surface":"laminated_two_sided","finish":"","brand":"","brand_basis":""}'::jsonb)||
 '{"finish_confirmation":{"basis":"owner_confirmed_supplier_item","release":"Labor V5.18","raw_description":"טווין 17 ממ 2* דימנוד","surface_trade_name":"Diamond","manufacturer":"unverified"}}'::jsonb
where row_id='14881f83-2796-4350-886e-fedd02414c56' and company_id='080';
insert into public.reference_material_family_attributes(family_id,attribute_code,attribute_name,attribute_role,value_type,required,sort_order)
values('4c387030-bd83-44a9-917d-0e306ff46cd7','surface','Surface','secondary','enum',false,60)
on conflict(family_id,attribute_code) do nothing;
insert into public.reference_material_model_attribute_values(material_model_id,family_id,attribute_code,attribute_value)
values('c29f41cb-7386-4acd-a150-63e06d469c1c','4c387030-bd83-44a9-917d-0e306ff46cd7','surface','"laminated_two_sided"'::jsonb)
on conflict(material_model_id,attribute_code) do update set attribute_value=excluded.attribute_value;
update public.reference_material_models set canonical_name='Laminated plywood 17 mm two-sided',updated_at=now()
where material_model_id='c29f41cb-7386-4acd-a150-63e06d469c1c';
update public.reference_market_material_listings set canonical_market_name='Laminated plywood 17 mm two-sided',updated_at=now()
where market_material_listing_id='99bd5cac-6c46-447a-9873-82727d4cf71a' and material_model_id='c29f41cb-7386-4acd-a150-63e06d469c1c';
update public.market_material_model_prices set price_low=110,price_typical=110,price_high=110,unit='sheet',
 pricing_method='derived_from_israel_anchor',confidence=72,anchor_count=1,
 formula_description='Owner-approved supplier anchor: two-sided laminated plywood 17 mm, 2440 x 1220 mm, ILS 110 per sheet excluding VAT. Printed quantity 6 x 110 = 660; source date 2026-11-16.',
 model_metadata=model_metadata||'{"price_basis":"owner_approved_supplier_anchor","source_company_material_id":"93990486-4d71-4dc1-a7b5-a5f9e8bd3988","source_offer_id":"36e23c6e-be2d-4ff7-b26e-c200be78ea19","source_description":"טווין 17 ממ 2* דימנוד","surface":"laminated_two_sided","sheet_length_mm":2440,"sheet_width_mm":1220,"vat_included":false,"source_date":"2026-11-16","source_surface_trade_name":"Diamond","source_manufacturer":"unverified","release":"Labor V5.18"}'::jsonb,
 effective_from='2026-12-04',updated_at=now()
where model_price_id='e9a94fa7-c24d-5c2e-b334-db71a4fd12d3' and material_id='46e13892-7120-5eff-8cdd-df32be0fb45c' and market_code='IL' and status='active';
update public.reference_market_material_supply_formats set supply_format_code='standard_2440x1220',
 purchasable_dimensions='{"length_mm":2440,"width_mm":1220,"format_source":"owner_approved_supplier_anchor"}'::jsonb,updated_at=now()
where supply_format_id='1de4cf60-7953-4374-b837-8e0bdd580d5e' and market_material_listing_id='99bd5cac-6c46-447a-9873-82727d4cf71a';
-- Preserve the accepted17mm default for an explicitly selected RAW sheet.
-- It never applies to an unspecified panel or changes the old raw price.
do $$ begin
 if exists(select 1 from public.reference_material_family_default_variants
 where family_id='4c387030-bd83-44a9-917d-0e306ff46cd7' and priority=9
 and default_variant_id<>'260c4939-3a3d-5c45-a205-324e2c03b3b3') then raise exception 'Raw plywood default priority is already assigned';end if;
end $$;
insert into public.reference_material_family_default_variants(default_variant_id,family_id,reference_position_id,default_specifications,applicability_specifications,priority,active)
values('260c4939-3a3d-5c45-a205-324e2c03b3b3','4c387030-bd83-44a9-917d-0e306ff46cd7','c61befe4-229e-4a80-a30e-a712da72e6be',
 '{"thickness":17,"surface":"raw"}'::jsonb,'{"surface":"raw"}'::jsonb,9,true)
on conflict(family_id,priority) do update set default_specifications=excluded.default_specifications,
 applicability_specifications=excluded.applicability_specifications,reference_position_id=excluded.reference_position_id,active=true,updated_at=now();

-- Activate after the matching finish, price and actual purchase format exist.
update public.reference_material_family_default_variants set
 default_specifications=default_specifications||'{"thickness":17,"surface":"laminated_two_sided"}'::jsonb,
 reference_position_id='c29f41cb-7386-4acd-a150-63e06d469c1c',updated_at=now()
where default_variant_id='2f9d724a-c596-4121-aaf0-edf1de6466c4' and family_id='4c387030-bd83-44a9-917d-0e306ff46cd7';
commit;
