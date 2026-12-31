-- Lærlingjakt database v1
-- Bedriftsregister (for navn og verifisering av bedriftskontoer)
create table if not exists public.companies(
  org_no text primary key check (org_no ~ '^\d{9}$'),
  name text not null, mail text, web text, fylke text);
alter table public.companies enable row level security;

-- Elevprofiler (synk mellom enheter senere)
create table if not exists public.student_profiles(
  user_id uuid primary key default auth.uid() references auth.users on delete cascade,
  data jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now());
alter table public.student_profiles enable row level security;
drop policy if exists "egen profil" on public.student_profiles;
create policy "egen profil" on public.student_profiles for all to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());
grant select, insert, update, delete on public.student_profiles to authenticated;

-- Søknader sendt via Lærlingjakt
create table if not exists public.applications(
  id uuid primary key default gen_random_uuid(),
  student_id uuid not null default auth.uid() references auth.users on delete cascade,
  org_no text not null check (org_no ~ '^\d{9}$'),
  company_name text, fag text,
  student_name text, student_email text, student_phone text, school text,
  letter text check (length(letter) <= 8000),
  status text not null default 'ny' check (status in ('ny','lest','intervju','ansatt','avslag')),
  outcome text check (outcome in ('fikk','ikke')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (student_id, org_no));
create index if not exists applications_org on public.applications(org_no, created_at desc);
alter table public.applications enable row level security;

-- Bedriftsmedlemmer
create table if not exists public.company_members(
  user_id uuid not null references auth.users on delete cascade,
  org_no text not null check (org_no ~ '^\d{9}$'),
  email text, verified boolean not null default false,
  created_at timestamptz not null default now(),
  primary key (user_id, org_no));
alter table public.company_members enable row level security;
drop policy if exists "egne medlemskap" on public.company_members;
create policy "egne medlemskap" on public.company_members for select to authenticated using (user_id = auth.uid());
grant select on public.company_members to authenticated;

create or replace function public.is_member(p_org text) returns boolean
language sql stable security definer set search_path = public as $$
  select exists(select 1 from company_members where org_no = p_org and user_id = auth.uid() and verified)
$$;

drop policy if exists "elev ser egne" on public.applications;
create policy "elev ser egne" on public.applications for select to authenticated
  using (student_id = auth.uid() or public.is_member(org_no));
drop policy if exists "elev sender" on public.applications;
create policy "elev sender" on public.applications for insert to authenticated
  with check (student_id = auth.uid());
drop policy if exists "elev trekker" on public.applications;
create policy "elev trekker" on public.applications for delete to authenticated
  using (student_id = auth.uid());
grant select, delete on public.applications to authenticated;
grant insert (org_no, company_name, fag, student_name, student_email, student_phone, school, letter) on public.applications to authenticated;

-- Bedriftsprofiler (offentlige)
create table if not exists public.company_profiles(
  org_no text primary key check (org_no ~ '^\d{9}$'),
  open boolean not null default false, places int check (places between 0 and 99),
  deadline date, fag text[] not null default '{}', description text check (length(description) <= 600),
  contact_mail text, contact_tlf text,
  plan text not null default 'gratis',
  updated_at timestamptz not null default now());
alter table public.company_profiles enable row level security;
drop policy if exists "alle leser" on public.company_profiles;
create policy "alle leser" on public.company_profiles for select to anon, authenticated using (true);
drop policy if exists "medlem skriver" on public.company_profiles;
create policy "medlem skriver" on public.company_profiles for insert to authenticated with check (public.is_member(org_no));
drop policy if exists "medlem oppdaterer" on public.company_profiles;
create policy "medlem oppdaterer" on public.company_profiles for update to authenticated using (public.is_member(org_no)) with check (public.is_member(org_no));
grant select on public.company_profiles to anon, authenticated;
grant insert (org_no, open, places, deadline, fag, description, contact_mail, contact_tlf, updated_at),
      update (open, places, deadline, fag, description, contact_mail, contact_tlf, updated_at)
  on public.company_profiles to authenticated;

-- Hendelser (visninger og klikk), bare innsetting
create table if not exists public.events(
  id bigserial primary key,
  org_no text not null check (org_no ~ '^\d{9}$'),
  kind text not null check (kind in ('view','contact')),
  session uuid default auth.uid(),
  created_at timestamptz not null default now());
create index if not exists events_org on public.events(org_no, created_at desc);
alter table public.events enable row level security;
drop policy if exists "logg" on public.events;
create policy "logg" on public.events for insert to authenticated with check (session = auth.uid());
grant insert on public.events to authenticated;
grant usage on sequence public.events_id_seq to authenticated;

-- Funksjoner
create or replace function public.claim_company(p_org text) returns json
language plpgsql security definer set search_path = public as $$
declare e text := lower(coalesce(auth.jwt()->>'email','')); c companies; d text; ok boolean := false;
  free text[] := array['gmail.com','hotmail.com','hotmail.no','outlook.com','live.no','live.com','yahoo.com','yahoo.no','icloud.com','me.com','online.no','msn.com','getmail.no','start.no','frisurf.no','broadpark.no'];
begin
  if auth.uid() is null or e = '' or coalesce((auth.jwt()->>'is_anonymous')::boolean,false) then
    raise exception 'Logg inn med e-post først'; end if;
  select * into c from companies where org_no = p_org;
  if not found then raise exception 'Fant ingen godkjent lærebedrift med dette organisasjonsnummeret'; end if;
  d := split_part(e,'@',2);
  if lower(coalesce(c.mail,'')) = e then ok := true;
  elsif not (d = any(free)) and (
        d = lower(split_part(coalesce(c.mail,''),'@',2))
     or d = lower(regexp_replace(regexp_replace(coalesce(c.web,''),'^(https?://)?(www\.)?',''),'/.*$',''))) then ok := true;
  end if;
  insert into company_members(user_id, org_no, email, verified) values (auth.uid(), p_org, e, ok)
    on conflict (user_id, org_no) do update set verified = company_members.verified or excluded.verified, email = excluded.email;
  return json_build_object('org_no', c.org_no, 'name', c.name,
    'verified', (select verified from company_members where user_id = auth.uid() and org_no = p_org));
end $$;

create or replace function public.my_companies() returns table(org_no text, name text, verified boolean)
language sql stable security definer set search_path = public as $$
  select m.org_no, c.name, m.verified from company_members m join companies c using (org_no) where m.user_id = auth.uid()
$$;

create or replace function public.set_application_status(p_id uuid, p_status text) returns void
language plpgsql security definer set search_path = public as $$
begin
  if p_status not in ('ny','lest','intervju','ansatt','avslag') then raise exception 'Ugyldig status'; end if;
  update applications set status = p_status, updated_at = now() where id = p_id and is_member(org_no);
  if not found then raise exception 'Ingen tilgang'; end if;
end $$;

create or replace function public.set_outcome(p_id uuid, p_outcome text) returns void
language sql security definer set search_path = public as $$
  update applications set outcome = nullif(p_outcome,''), updated_at = now() where id = p_id and student_id = auth.uid()
$$;

create or replace function public.company_stats(p_org text, p_days int) returns json
language plpgsql stable security definer set search_path = public as $$
declare since timestamptz := now() - make_interval(days => greatest(1, least(p_days, 400)));
begin
  if not is_member(p_org) then raise exception 'Ingen tilgang'; end if;
  return json_build_object(
    'views', (select count(*) from events where org_no = p_org and kind = 'view' and created_at >= since),
    'contacts', (select count(*) from events where org_no = p_org and kind = 'contact' and created_at >= since),
    'prev_apps', (select count(*) from applications where org_no = p_org and created_at < since and created_at >= since - (now() - since)));
end $$;

create or replace function public.delete_me() returns void
language sql security definer set search_path = public, auth as $$
  delete from auth.users where id = auth.uid()
$$;

revoke all on function public.claim_company(text), public.my_companies(), public.set_application_status(uuid,text),
  public.set_outcome(uuid,text), public.company_stats(text,int), public.delete_me(), public.is_member(text) from public, anon;
grant execute on function public.claim_company(text), public.my_companies(), public.set_application_status(uuid,text),
  public.set_outcome(uuid,text), public.company_stats(text,int), public.delete_me(), public.is_member(text) to authenticated;

-- v2 (28.12.2026): my_companies returnerer også fylke
drop function if exists public.my_companies();
create function public.my_companies() returns table(org_no text, name text, fylke text, verified boolean)
language sql stable security definer set search_path = public as $$
  select m.org_no, c.name, c.fylke, m.verified from company_members m join companies c using (org_no) where m.user_id = auth.uid()
$$;
revoke all on function public.my_companies() from public, anon;
grant execute on function public.my_companies() to authenticated;

-- v3 (29.12.2026): bedriften kan lagre profilen, og styrer selv hvem som ser søkerne. Erstatter claim_company over.
grant update (org_no) on public.company_profiles to authenticated;
-- ===== Only the right people at a company see applicants =====
-- Who gets in:
--   1. The company's registered email. Always, and nobody can remove it.
--   2. People that the company has let in from its own dashboard.
--   3. If no email is registered: the first person with an address on the company's own website domain.
-- Everyone else becomes a request and sees nothing until the company, or James, lets them in.
-- "admin" = may decide who else gets in.
create schema if not exists private;
revoke all on schema private from public, anon, authenticated;

do $$ begin
  if not exists (select 1 from information_schema.columns
      where table_schema = 'public' and table_name = 'company_members' and column_name = 'admin') then
    alter table public.company_members add column admin boolean not null default false;
    -- Runs once: anyone let in under the old, looser rules must be confirmed again.
    update public.company_members m set
      admin    = exists (select 1 from public.companies c where c.org_no = m.org_no and lower(trim(c.mail)) = lower(m.email)),
      verified = exists (select 1 from public.companies c where c.org_no = m.org_no and lower(trim(c.mail)) = lower(m.email));
  end if;
end $$;

create table if not exists public.company_invites(
  org_no text not null references public.companies on delete cascade,
  email text not null check (email = lower(email) and length(email) <= 254),
  created_at timestamptz not null default now(),
  primary key (org_no, email));
alter table public.company_invites enable row level security;   -- no policies = only the functions below can use it
revoke all on public.company_invites from public, anon, authenticated;

create or replace function private.mail_domain(p text) returns text
language sql immutable set search_path = '' as $$
  select nullif(lower(split_part(trim(coalesce(p,'')),'@',2)),'') $$;
create or replace function private.web_domain(p text) returns text
language sql immutable set search_path = '' as $$
  select nullif(regexp_replace(regexp_replace(lower(trim(coalesce(p,''))),'^(https?://)?(www[.])?',''),'[/:?#].*$',''),'') $$;

create or replace function public.claim_company(p_org text) returns json
language plpgsql security definer set search_path = '' as $$
declare
  u uuid := auth.uid(); e text := lower(trim(coalesce(auth.jwt()->>'email',''))); d text;
  c public.companies; reg text; adm boolean := false; ok boolean := false; managed boolean;
  -- Addresses that anyone, or any pupil, can have.
  shared text[] := array['gmail.com','googlemail.com','hotmail.com','hotmail.no','outlook.com','live.no','live.com','yahoo.com','yahoo.no','ymail.com','icloud.com','me.com','mac.com','online.no','msn.com','getmail.no','start.no','frisurf.no','broadpark.no','c2i.net','lyse.net','epost.no','enivest.net','mimer.no','haugnett.no','tiscali.no','gmx.com','ebnett.no','chello.no','sensewave.com','aol.com','aol.no','proton.me','protonmail.com','altibox.no','osloskolen.no','skole.rogfk.no'];
begin
  if u is null or e = '' or coalesce((auth.jwt()->>'is_anonymous')::boolean,false) then
    raise exception 'Logg inn med e-post først'; end if;
  select * into c from public.companies where org_no = p_org for update;   -- one at a time per company
  if not found then raise exception 'Fant ingen godkjent lærebedrift med dette organisasjonsnummeret'; end if;
  reg := nullif(lower(trim(coalesce(c.mail,''))),'');
  d := private.mail_domain(e);
  select exists (select 1 from public.company_members m where m.org_no = p_org and m.admin) into managed;
  if reg = e then adm := true; ok := true;
  elsif exists (select 1 from public.company_invites i where i.org_no = p_org and i.email = e) then ok := true;
  elsif reg is null and not managed and d = private.web_domain(c.web) and not (d = any(shared))
    and not exists (select 1 from public.companies o where o.org_no <> p_org
      and (private.mail_domain(o.mail) = d or private.web_domain(o.web) = d)) then adm := true; ok := true;
  end if;
  insert into public.company_members as m (user_id, org_no, email, verified, admin) values (u, p_org, e, ok, adm)
    on conflict (user_id, org_no) do update set email = excluded.email,
      verified = m.verified or excluded.verified, admin = m.admin or excluded.admin
    returning m.verified into ok;
  return json_build_object('org_no', c.org_no, 'name', c.name, 'verified', ok, 'managed', managed, 'mail', reg);
end $$;

-- Who has access. People who are not admin only see who to ask.
create or replace function public.company_team(p_org text) returns json
language plpgsql stable security definer set search_path = '' as $$
declare reg text; adm boolean;
begin
  if not public.is_member(p_org) then raise exception 'Ingen tilgang' using errcode = '42501'; end if;
  select nullif(lower(trim(coalesce(c.mail,''))),'') into reg from public.companies c where c.org_no = p_org;
  select m.admin into adm from public.company_members m where m.org_no = p_org and m.user_id = auth.uid();
  return json_build_object('admin', adm, 'people', (select coalesce(json_agg(x order by x.st, x.email), '[]'::json) from (
    select m.email, case when not m.verified then 'ber' when m.admin then 'styrer' else 'inne' end as st,
           m.user_id = auth.uid() as me, m.email is not distinct from reg as fast
      from public.company_members m where m.org_no = p_org and (adm or m.admin)
    union all
    select i.email, 'invitert', false, false from public.company_invites i where i.org_no = p_org and adm
      and not exists (select 1 from public.company_members m where m.org_no = p_org and m.email = i.email)) x));
end $$;

-- The company lets someone in (p_on = true) or takes the access away (false).
create or replace function public.company_access(p_org text, p_email text, p_on boolean) returns void
language plpgsql security definer set search_path = '' as $$
declare e text := lower(trim(coalesce(p_email,''))); reg text;
begin
  select nullif(lower(trim(coalesce(c.mail,''))),'') into reg from public.companies c where c.org_no = p_org for update;
  if not exists (select 1 from public.company_members m where m.org_no = p_org and m.user_id = auth.uid() and m.verified and m.admin) then
    raise exception 'Ingen tilgang' using errcode = '42501'; end if;
  if e !~ '^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$' or length(e) > 254 then raise exception 'Skriv inn en gyldig e-postadresse.'; end if;
  if p_on then
    if (select count(*) from public.company_invites i where i.org_no = p_org) >= 20 then raise exception 'Dere kan slippe inn opptil 20 personer.'; end if;
    insert into public.company_invites(org_no, email) values (p_org, e) on conflict do nothing;
    update public.company_members m set verified = true where m.org_no = p_org and m.email = e;
  else
    if e = reg then raise exception 'Bedriftens registrerte e-post kan ikke fjernes.'; end if;
    if exists (select 1 from public.company_members m where m.org_no = p_org and m.email = e and m.user_id = auth.uid()) then
      raise exception 'Du kan ikke fjerne deg selv.'; end if;
    delete from public.company_invites i where i.org_no = p_org and i.email = e;
    delete from public.company_members m where m.org_no = p_org and m.email = e;
  end if;
end $$;

-- For James, from the SQL Editor only. See who is waiting:   select * from private.company_requests;
create or replace view private.company_requests as
  select m.created_at, m.email, c.org_no, c.name, c.mail as registered_email, c.web as website,
         exists (select 1 from public.company_members a where a.org_no = m.org_no and a.admin) as company_can_answer
    from public.company_members m join public.companies c on c.org_no = m.org_no where not m.verified;
-- Let one in, after calling the company on a number you looked up yourself:
--   select private.approve_company('ORG-NUMBER', 'EMAIL');
create or replace function private.approve_company(p_org text, p_email text) returns text
language plpgsql set search_path = '' as $$
begin
  update public.company_members m set verified = true, admin = true where m.org_no = p_org and m.email = lower(trim(p_email));
  return case when found then 'OK' else 'No request found' end;
end $$;

revoke all on all functions in schema private from public, anon, authenticated;
revoke all on all tables in schema private from public, anon, authenticated;
revoke all on function public.claim_company(text), public.company_team(text), public.company_access(text,text,boolean) from public, anon;
grant execute on function public.claim_company(text), public.company_team(text), public.company_access(text,text,boolean) to authenticated;

-- v4 (29.12.2026): grenser for størrelse og antall. Kjørt i databasen 29.12.2026.
-- Lærlingjakt: size limits and fair counting. Safe to run more than once.
-- Changes no saved rows. The limits apply to new and changed rows.

-- 1. No giant texts
do $$ begin
  alter table public.applications add constraint applications_size check (
  coalesce(length(company_name),0) <= 300 and coalesce(length(fag),0) <= 200 and coalesce(length(student_name),0) <= 200
  and coalesce(length(student_email),0) <= 254 and coalesce(length(student_phone),0) <= 60 and coalesce(length(school),0) <= 200) not valid;
exception when duplicate_object then null; end $$;
do $$ begin
  alter table public.student_profiles add constraint student_profiles_size check (length(data::text) <= 100000) not valid;
exception when duplicate_object then null; end $$;
do $$ begin
  alter table public.company_profiles add constraint company_profiles_size check (
  coalesce(length(contact_mail),0) <= 254 and coalesce(length(contact_tlf),0) <= 100
  and cardinality(fag) <= 300 and length(fag::text) <= 20000) not valid;
exception when duplicate_object then null; end $$;

-- 2. At most 300 applications per student
create schema if not exists private;
create or replace function private.applications_limit() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  perform pg_advisory_xact_lock(hashtextextended('app' || new.student_id::text, 0));
  if (select count(*) from public.applications a where a.student_id = new.student_id) >= 300 then
    raise exception 'Du kan ikke registrere flere søknader.' using errcode = '23514'; end if;
  return new;
end $$;
create or replace trigger applications_limit before insert on public.applications for each row execute function private.applications_limit();

-- 3. A view or click counts once per person, company and day, and at most 300 a day per person. The rest is ignored quietly.
create index if not exists events_session on public.events(session, created_at);
create or replace function private.events_once() returns trigger
language plpgsql security definer set search_path = '' as $$
declare since timestamptz := date_trunc('day', now() at time zone 'Europe/Oslo') at time zone 'Europe/Oslo';
begin
  if new.session is null then return null; end if;
  perform pg_advisory_xact_lock(hashtextextended('ev' || new.session::text, 0));
  if exists (select 1 from public.events e where e.session = new.session and e.created_at >= since and e.org_no = new.org_no and e.kind = new.kind)
    or (select count(*) from public.events e where e.session = new.session and e.created_at >= since) >= 300 then return null; end if;
  return new;
end $$;
create or replace trigger events_once before insert on public.events for each row execute function private.events_once();
-- The browser may only say which company and what kind. Person and time are filled in by the database.
revoke insert on public.events from anon, authenticated;
grant insert (org_no, kind) on public.events to authenticated;
revoke all on function private.applications_limit(), private.events_once() from public, anon, authenticated;

select case when (select count(*) from pg_constraint where conname in ('applications_size','student_profiles_size','company_profiles_size')) = 3
         and (select count(*) from pg_trigger where tgname in ('applications_limit','events_once') and tgenabled = 'O') = 2
         and not has_column_privilege('authenticated','public.events','created_at','INSERT')
         and has_column_privilege('authenticated','public.events','kind','INSERT')
       then 'ALL OK' else 'SOMETHING IS MISSING' end as "Result";

-- v5: eleven kan velge å dele CV-tekst og karakterer med bedriften. Må kjøres FØR nettsiden oppdateres. Trygt å kjøre flere ganger.
-- Slettes sammen med søknaden (delete_me). Bare eleven kan endre dem, og bare i egne søknader. Hvem som ser søknaden, er uendret.
alter table public.applications add column if not exists cv text, add column if not exists grades text;
do $$ begin
  alter table public.applications add constraint applications_shared_size check (
  coalesce(length(cv),0) <= 10000 and coalesce(length(grades),0) <= 2000) not valid;
exception when duplicate_object then null; end $$;
drop policy if exists "elev endrer deling" on public.applications;
create policy "elev endrer deling" on public.applications for update to authenticated
  using (student_id = auth.uid()) with check (student_id = auth.uid());
revoke update on public.applications from anon, authenticated;
grant insert (cv, grades), update (cv, grades) on public.applications to authenticated;
notify pgrst, 'reload schema';

select case when has_column_privilege('authenticated','public.applications','cv','INSERT')
         and has_column_privilege('authenticated','public.applications','grades','UPDATE')
         and not has_column_privilege('authenticated','public.applications','status','UPDATE')
         and (select relrowsecurity from pg_class where oid = 'public.applications'::regclass)
         and exists (select 1 from pg_constraint where conname = 'applications_shared_size')
       then 'ALL OK' else 'SOMETHING IS MISSING' end as "Result";
