-- Owner-approved MVP hardening. No application rows or issued history change.
begin;

-- This compatibility view must not provide browser writes to its owner table.
-- Existing SELECT permissions and service-role operations are preserved.
revoke insert, update, delete, truncate, references, trigger
    on public.reference_material_family_categories
    from public, anon, authenticated;

alter table public.rfq_estimate_pricing_overrides
    add constraint rfq_estimate_sale_price_nonnegative_finite
    check (field <> 'sale_price_unit' or (
        value >= 0 and value not in ('NaN'::numeric, 'Infinity'::numeric, '-Infinity'::numeric)
    ));

commit;
