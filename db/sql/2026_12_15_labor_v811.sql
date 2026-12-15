begin;
set local lock_timeout = '3s';
alter table public.market_operation_service_prices
  drop constraint if exists market_operation_service_prices_unit_check,
  add constraint market_operation_service_prices_unit_check check (unit in ('piece','square_meter'));

create or replace function public.save_rfq_manual_quantity(
  p_estimate_id text, p_run_id text, p_object_id text, p_quantity numeric
) returns jsonb language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null or p_quantity is null or not (p_quantity between 1 and 99999)
     or p_quantity <> trunc(p_quantity) or p_object_id !~ '^manual-[a-f0-9]{32}$' then
    raise exception 'Invalid manual quantity request';
  end if;
  update public.rfq_estimate_pricing_overrides p
  set manual_item = jsonb_set(p.manual_item, '{quantity}', to_jsonb(p_quantity::integer)), updated_at = now()
  from public.rfq_estimates e join public.company_members m on m.company_id = e.company_id
  where m.user_id = auth.uid() and e.run_id = p_run_id and e.estimate_id = p_estimate_id
    and p.estimate_id = e.estimate_id and p.object_key = p_object_id
    and p.field = 'sale_price_unit' and p.manual_item is not null;
  if not found then raise exception 'Manual item unavailable'; end if;
  return jsonb_build_object('quantity', p_quantity::integer);
end;
$$;
revoke all on function public.save_rfq_manual_quantity(text,text,text,numeric) from public, anon;
grant execute on function public.save_rfq_manual_quantity(text,text,text,numeric) to authenticated;
notify pgrst, 'reload schema';
commit;
