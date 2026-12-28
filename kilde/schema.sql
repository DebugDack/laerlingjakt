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
