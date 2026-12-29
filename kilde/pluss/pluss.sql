-- Lærlingjakt Pluss: tilgang, koder og forbruk av AI.
-- Kjøres én gang i Supabase → SQL Editor. Trygt å kjøre på nytt. Endrer ingen eksisterende tabeller.
-- Siste linje lager en kode til testere og viser den. Koder skal aldri ligge i repoet (det er åpent).

create schema if not exists private;
revoke all on schema private from public, anon, authenticated;

-- En kode kan brukes på max_uses enheter. Betaling kan senere bare lage en kode her.
create table if not exists private.pluss_codes(
  code text primary key,
  note text,
  max_uses int not null default 3 check (max_uses > 0),
  uses int not null default 0,
  valid_until date not null,
  created_at timestamptz not null default now());

create table if not exists private.pluss_access(
  user_id uuid primary key references auth.users on delete cascade,
  code text references private.pluss_codes on delete cascade,
  valid_until date not null,
  created_at timestamptz not null default now());

-- user_id blir tom når eleven sletter dataene sine, så månedstaket fortsatt stemmer.
create table if not exists private.ai_uses(
  id bigserial primary key,
  user_id uuid references auth.users on delete set null,
  kind text not null,
  created_at timestamptz not null default now());
create index if not exists ai_uses_user on private.ai_uses(user_id, created_at);
create index if not exists ai_uses_created on private.ai_uses(created_at);

-- Bryter og månedstak for alle elever samlet.
create table if not exists private.ai_config(
  one boolean primary key default true check (one),
  enabled boolean not null default true,
  month_max int not null default 1000);
insert into private.ai_config default values on conflict do nothing;

alter table private.pluss_codes enable row level security;
alter table private.pluss_access enable row level security;
alter table private.ai_uses enable row level security;
alter table private.ai_config enable row level security;
revoke all on all tables in schema private from public, anon, authenticated;

-- Grenser per elev for hele sesongen: brev 100, øving (ringemanus, intervju, CV) 60, e-postsøk 6 (8 bedrifter hver gang).
create or replace function private.ai_group(p_kind text) returns text
language sql immutable set search_path = '' as $$
  select case when p_kind = 'letter' then 'letter' when p_kind in ('call','interview','cv') then 'prep' when p_kind = 'mail' then 'mail' end
$$;
create or replace function private.ai_max(p_group text) returns int
language sql immutable set search_path = '' as $$
  select case p_group when 'letter' then 100 when 'prep' then 60 when 'mail' then 6 end
$$;

create or replace function public.pluss_status() returns json
language sql stable security definer set search_path = '' as $$
  select coalesce((select json_build_object('active', true, 'until', a.valid_until)
    from private.pluss_access a
    where a.user_id = (select auth.uid()) and a.valid_until >= (now() at time zone 'Europe/Oslo')::date),
    json_build_object('active', false))
$$;

create or replace function public.pluss_redeem(p_code text) returns json
language plpgsql security definer set search_path = '' as $$
declare u uuid := auth.uid(); c private.pluss_codes; k text := upper(regexp_replace(coalesce(p_code,''), '[^A-Za-z0-9]', '', 'g'));
begin
  if u is null then raise exception 'Ingen bruker' using errcode = '42501'; end if;
  select * into c from private.pluss_codes where code = k for update;
  if not found or c.valid_until < (now() at time zone 'Europe/Oslo')::date then
    return json_build_object('active', false, 'why', 'ugyldig'); end if;
  if exists (select 1 from private.pluss_access where user_id = u and code = k) then
    return json_build_object('active', true, 'until', c.valid_until); end if;
  if c.uses >= c.max_uses then return json_build_object('active', false, 'why', 'brukt'); end if;
  update private.pluss_codes set uses = uses + 1 where code = k;
  insert into private.pluss_access(user_id, code, valid_until) values (u, k, c.valid_until)
    on conflict (user_id) do update set code = excluded.code, valid_until = excluded.valid_until, created_at = now();
  return json_build_object('active', true, 'until', c.valid_until);
end $$;

-- Kalles av Edge-funksjonen «ai» med elevens egen innlogging, før AI-en brukes. Teller bruken.
create or replace function public.ai_use(p_kind text) returns json
language plpgsql security definer set search_path = '' as $$
declare u uuid := auth.uid(); a private.pluss_access; g text := private.ai_group(p_kind); f private.ai_config;
begin
  if u is null then raise exception 'Ingen bruker' using errcode = '42501'; end if;
  if g is null then raise exception 'Ukjent type' using errcode = '22023'; end if;
  select * into a from private.pluss_access where user_id = u for update;   -- låser, så to kall samtidig ikke går over grensen
  if not found or a.valid_until < (now() at time zone 'Europe/Oslo')::date then
    return json_build_object('ok', false, 'why', 'pluss'); end if;
  select * into f from private.ai_config for update;
  if not found or not f.enabled or (select count(*) from private.ai_uses where created_at >= date_trunc('month', now())) >= f.month_max then
    return json_build_object('ok', false, 'why', 'stopp'); end if;
  if (select count(*) from private.ai_uses x where x.user_id = u and x.created_at >= a.created_at and private.ai_group(x.kind) = g) >= private.ai_max(g) then
    return json_build_object('ok', false, 'why', 'kvote'); end if;
  insert into private.ai_uses(user_id, kind) values (u, p_kind);
  return json_build_object('ok', true);
end $$;

revoke all on function public.pluss_status(), public.pluss_redeem(text), public.ai_use(text) from public, anon;
grant execute on function public.pluss_status(), public.pluss_redeem(text), public.ai_use(text) to authenticated;

-- Lager en tilfeldig kode. Bare du kan kjøre denne, fra SQL Editor.
create or replace function private.new_code(p_uses int, p_until date, p_note text default null) returns text
language plpgsql set search_path = '' as $$
declare k text;
begin
  k := upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 10));
  insert into private.pluss_codes(code, max_uses, valid_until, note) values (k, p_uses, p_until, p_note);
  return substr(k,1,5) || '-' || substr(k,6);
end $$;
revoke all on all functions in schema private from public, anon, authenticated;

-- Kode til venner som tester: 20 enheter, ut august 2027. Lages bare én gang.
select private.new_code(20, '2027-08-31', 'Venner som tester')
where not exists (select 1 from private.pluss_codes where note = 'Venner som tester');
select substr(code,1,5) || '-' || substr(code,6) as "Kode til venner" from private.pluss_codes
where note = 'Venner som tester' order by created_at limit 1;
