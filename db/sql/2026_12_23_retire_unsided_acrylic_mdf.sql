-- Retire the original IL generic acrylic MDF listings only. Side-specific panels
-- and prior estimate links retain their identities. Never delete historical prices.
begin;
set local statement_timeout = '20s';
set local lock_timeout = '3s';

with retired as (
    update public.reference_market_material_listings
    set active = false
    where market_code = 'IL' and active and listing_code in (
        'il_gcm_f0ce60f8564d378b4ebc441c38fcb1ea',
        'il_gcm_13b2f5498def9c27c7051f9fe6ff9283',
        'il_gcm_4c516202d60e6f5f5eab05083db0abde',
        'il_gcm_77aea812231b550174db5bb7b1d54bc7',
        'il_gcm_1f374ced61dbe82921b0cbbd4da6e56f',
        'il_gcm_d9c315fce03853a162d2d3c56a732dfd',
        'il_gcm_53f407ce8d668918859e9406a41146d3',
        'il_gcm_235026e18680fa098364cce065d9abae',
        'il_gcm_94e40b032ab1a8a6f9bfbcd18aef0a61',
        'il_gcm_052390f4a8095e70058457dc87af975d',
        'il_gcm_b196e1e1aa829d7f242bb1ee05c19c3b'
    ) and exists (
        select 1 from public.reference_material_model_attribute_values a
        where a.material_model_id = reference_market_material_listings.material_model_id
          and a.attribute_code = 'surface' and a.attribute_value = '"acrylic"'::jsonb
    )
    returning market_material_listing_id
)
update public.market_material_model_prices p
set status = 'retired'
from public.reference_market_material_legacy_mappings m
join retired r on r.market_material_listing_id = m.market_material_listing_id
where m.legacy_material_id = p.material_id and m.market_code = 'IL'
  and p.market_code = 'IL' and p.status = 'active';

commit;
