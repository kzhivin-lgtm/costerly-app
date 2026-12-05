begin;

alter table public.overhead_settings
  add column if not exists delivery_minimum numeric(14, 2) not null default 0
    check (delivery_minimum >= 0 and delivery_minimum < 'Infinity'::numeric),
  add column if not exists installation_minimum numeric(14, 2) not null default 0
    check (installation_minimum >= 0 and installation_minimum < 'Infinity'::numeric);

alter table public.rfq_estimate_pricing_overrides
  drop constraint if exists rfq_estimate_pricing_overrides_field_check;
alter table public.rfq_estimate_pricing_overrides
  add constraint rfq_estimate_pricing_overrides_field_check
    check (field in ('sale_price_unit', 'production_time_working_days', 'architectural_percent'));
alter table public.rfq_estimate_pricing_overrides
  drop constraint if exists rfq_estimate_architectural_percent_check;
alter table public.rfq_estimate_pricing_overrides
  add constraint rfq_estimate_architectural_percent_check check (
    field <> 'architectural_percent'
    or (object_key = '__project__' and value between 0 and 100 and value = trunc(value))
  );

commit;
