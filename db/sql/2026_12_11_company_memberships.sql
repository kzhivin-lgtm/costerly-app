-- Allow several companies per verified Auth account. Existing memberships
-- remain in place, with their role and joined_at preserved.
begin;

alter table public.company_members
    drop constraint company_members_pkey,
    add primary key (user_id, company_id);

create or replace function public.create_company_from_invite(
    p_token_hash text, p_user_id uuid, p_company_id text, p_display_name text
) returns text
language plpgsql security invoker set search_path = pg_catalog, public
as $$
declare
    v_join_token text;
begin
    if p_company_id is null or p_company_id !~ '^[0-9]{3}$' then
        raise exception 'Company ID is invalid';
    end if;
    if coalesce(length(trim(p_display_name)), 0) = 0 then
        raise exception 'Company name is required';
    end if;
    select i.join_token into v_join_token
    from public.company_creation_invites i
    where i.token_hash = p_token_hash and i.used_at is null
    for update;
    if not found then
        raise exception 'Company creation link is invalid or already used';
    end if;

    insert into public.companies(company_id, company_name)
    values (p_company_id, trim(p_display_name));
    insert into public.company_members(user_id, company_id, role)
    values (p_user_id, p_company_id, 'owner');
    insert into public.company_join_links(company_id, join_token)
    values (p_company_id, v_join_token);
    update public.company_creation_invites
    set used_at = now(), created_company_id = p_company_id
    where token_hash = p_token_hash;
    return p_company_id;
end $$;

create or replace function public.join_company_by_one_time_invite(
    p_token_hash text, p_user_id uuid
) returns text
language plpgsql security definer set search_path = public
as $$
declare
    v_company_id text;
begin
    select i.company_id into v_company_id
    from public.company_member_invites i
    where i.token_hash = p_token_hash and i.used_at is null and i.expires_at > now()
    for update;
    if not found then
        raise exception 'Company invitation is invalid, expired, or already used';
    end if;

    insert into public.company_members(user_id, company_id, role)
    values (p_user_id, v_company_id, 'member')
    on conflict (user_id, company_id) do nothing;
    if not found then
        raise exception 'This account already belongs to this company';
    end if;

    update public.company_member_invites
    set used_at = now(), used_by = p_user_id
    where token_hash = p_token_hash;
    return v_company_id;
end $$;

revoke all on function public.create_company_from_invite(text, uuid, text, text),
    public.join_company_by_one_time_invite(text, uuid) from public, anon, authenticated;
grant execute on function public.create_company_from_invite(text, uuid, text, text),
    public.join_company_by_one_time_invite(text, uuid) to service_role;

commit;
