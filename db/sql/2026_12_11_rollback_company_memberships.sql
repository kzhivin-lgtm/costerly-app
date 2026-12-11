-- Restore V6 membership uniqueness and invitation functions without changing any rows.
begin;
set local lock_timeout = '5s';
lock table public.company_members in access exclusive mode;

do $$
begin
    if not exists (
        select 1 from pg_constraint
        where conrelid = 'public.company_members'::regclass
          and conname = 'company_members_pkey'
          and pg_get_constraintdef(oid) = 'PRIMARY KEY (user_id, company_id)'
    ) then
        raise exception 'Expected V7 membership key was not found';
    end if;
    if exists (select 1 from public.company_members group by user_id having count(*) > 1) then
        raise exception 'Multiple memberships exist. Stop before changing any company access';
    end if;
end $$;

alter table public.company_members
    drop constraint company_members_pkey,
    add primary key (user_id);

create or replace function public.create_company_from_invite(
    p_token_hash text, p_user_id uuid, p_company_id text, p_display_name text
) returns text
language plpgsql security invoker set search_path = pg_catalog, public
as $$
declare
    v_join_token text;
begin
    if length(trim(p_display_name)) = 0 then
        raise exception 'Company name is required';
    end if;
    select i.join_token into v_join_token
    from public.company_creation_invites i
    where i.token_hash = p_token_hash and i.used_at is null
    for update;
    if not found then
        raise exception 'Company creation link is invalid or already used';
    end if;
    if exists (select 1 from public.company_members where user_id = p_user_id) then
        raise exception 'User already belongs to a company';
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

revoke all on function public.create_company_from_invite(text, uuid, text, text)
    from public, anon, authenticated;
grant execute on function public.create_company_from_invite(text, uuid, text, text)
    to service_role;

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
    where i.token_hash = p_token_hash
      and i.used_at is null
      and i.expires_at > now()
    for update;

    if v_company_id is null then
        raise exception 'Company invitation is invalid, expired, or already used';
    end if;

    if exists (select 1 from public.company_members where user_id = p_user_id) then
        raise exception 'User already belongs to a company';
    end if;

    insert into public.company_members(user_id, company_id, role)
    values (p_user_id, v_company_id, 'member');

    update public.company_member_invites
    set used_at = now(), used_by = p_user_id
    where token_hash = p_token_hash;

    return v_company_id;
end $$;

revoke all on function public.join_company_by_one_time_invite(text, uuid)
    from public, anon, authenticated;
grant execute on function public.join_company_by_one_time_invite(text, uuid)
    to service_role;

commit;
