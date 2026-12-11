begin;

create table if not exists public.company_scoped_accounts (
    user_id uuid primary key references auth.users(id) on delete cascade,
    contact_email text not null check (contact_email = lower(trim(contact_email)))
);

create index if not exists company_scoped_accounts_contact_email_idx
    on public.company_scoped_accounts (contact_email);

create table if not exists public.company_auth_mail_attempts (
    kind text not null check (kind in ('company_signup', 'company_recovery')),
    scope_hash text not null,
    sent_at timestamptz not null,
    primary key (kind, scope_hash)
);

alter table public.company_scoped_accounts enable row level security;
alter table public.company_auth_mail_attempts enable row level security;
revoke all on public.company_scoped_accounts, public.company_auth_mail_attempts
    from public, anon, authenticated;
grant insert on public.company_scoped_accounts to service_role;

create or replace function public.company_auth_accounts_for_email(p_email text)
returns table (login_email text, company_id text, company_name text, scoped boolean)
language sql stable security definer set search_path = pg_catalog, public
as $$
    with accounts as (
        select u.id, u.email::text, false as scoped
        from auth.users u
        where lower(u.email) = lower(trim(p_email))
          and u.email_confirmed_at is not null
          and not exists (
              select 1 from public.company_scoped_accounts s where s.user_id = u.id
          )
        union all
        select u.id, u.email::text, true
        from public.company_scoped_accounts s
        join auth.users u on u.id = s.user_id
        where s.contact_email = lower(trim(p_email)) and u.email_confirmed_at is not null
    )
    select a.email, c.company_id, c.company_name, a.scoped
    from accounts a
    join public.company_members m on m.user_id = a.id
    join public.companies c on c.company_id = m.company_id
    order by c.company_id;
$$;

create or replace function public.reserve_company_auth_mail(p_kind text, p_scope_hash text)
returns boolean
language plpgsql security definer set search_path = pg_catalog, public
as $$
begin
    if p_kind = 'company_signup' and not exists (
        select 1 from public.company_creation_invites i
        where i.token_hash = p_scope_hash and i.used_at is null
    ) and not exists (
        select 1 from public.company_member_invites i
        where i.token_hash = p_scope_hash and i.used_at is null and i.expires_at > now()
    ) then
        return false;
    end if;

    insert into public.company_auth_mail_attempts (kind, scope_hash, sent_at)
    values (p_kind, p_scope_hash, now())
    on conflict (kind, scope_hash) do update set sent_at = excluded.sent_at
    where company_auth_mail_attempts.sent_at <= excluded.sent_at - interval '1 minute';
    return found;
end;
$$;

create or replace function public.ensure_company_contact_membership_is_unique()
returns trigger
language plpgsql security definer set search_path = pg_catalog, public
as $$
declare
    v_contact_email text;
begin
    select coalesce(s.contact_email, lower(u.email)) into v_contact_email
    from auth.users u
    left join public.company_scoped_accounts s on s.user_id = u.id
    where u.id = new.user_id;
    if v_contact_email is null then
        return new;
    end if;

    perform pg_advisory_xact_lock(hashtextextended(new.company_id || ':' || v_contact_email, 0));
    if exists (
        select 1 from public.company_auth_accounts_for_email(v_contact_email) a
        where a.company_id = new.company_id
    ) then
        raise exception 'This email already belongs to this company';
    end if;
    return new;
end;
$$;

drop trigger if exists company_contact_membership_is_unique on public.company_members;
create trigger company_contact_membership_is_unique before insert on public.company_members
    for each row execute function public.ensure_company_contact_membership_is_unique();

revoke all on function public.ensure_company_contact_membership_is_unique()
    from public, anon, authenticated;
revoke all on function public.company_auth_accounts_for_email(text),
    public.reserve_company_auth_mail(text, text) from public, anon, authenticated;
grant execute on function public.company_auth_accounts_for_email(text),
    public.reserve_company_auth_mail(text, text) to service_role;

commit;
