-- Lærlingjakt: private stats for the owner. Live since 29 Dec 2026. Page: statistikk.html
-- Column names come from kilde/schema.sql in the repo (28 Dec 2026).
--
-- Adds: one private table, one read-only function, two indexes.
-- Leaves every existing table, RLS policy and grant as it is.
-- The browser only ever gets totals. No names, emails, letters or user ids.

-- 1. Owner list. The "private" schema must NOT be added under
--    Project Settings > API > Exposed schemas.
create schema if not exists private;
revoke all on schema private from public, anon, authenticated;

create table if not exists private.owners(
  user_id uuid primary key references auth.users on delete cascade);
alter table private.owners enable row level security;   -- no policies = nobody gets in via the API
revoke all on private.owners from public, anon, authenticated;

create index if not exists events_created on public.events(created_at);
create index if not exists applications_created on public.applications(created_at);

-- 2. The only way in. Checks the caller first, then returns aggregates.
--    students : distinct anonymous ids with a view, contact click or application
--    apps     : applications marked as sent in the app
--    replies  : company set intervju/ansatt/avslag, or the student reported a result
--    got      : company set ansatt, or the student reported fikk
--    replies and got are counted on the date the application was SENT.
--    county   : the COMPANY's county. Events have no trade, so views and
--               contacts are null whenever a trade is selected.
--    Groups under 5 students are merged (k = ''), and hidden if still under 5.
create or replace function public.owner_stats(
  p_days int default 30, p_fylke text default null, p_fag text default null) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare
  today date := (now() at time zone 'Europe/Oslo')::date;
  w int; since timestamptz; res jsonb;
begin
  if not exists (select 1 from private.owners o where o.user_id = (select auth.uid())) then
    raise exception 'Ingen tilgang' using errcode = '42501';
  end if;
  if p_days is null or p_days not in (30, 91, 364) then raise exception 'Ugyldig periode'; end if;
  w := case when p_days = 30 then 1 else 7 end;
  since := ((today - 2 * p_days + 1)::timestamp) at time zone 'Europe/Oslo';

  with u as materialized (
    select e.session as sid, coalesce(c.fylke, '??') as fy, null::text as fag,
           today - (e.created_at at time zone 'Europe/Oslo')::date as age,
           (e.kind = 'view')::int as v, (e.kind = 'contact')::int as c, 0 as a, 0 as r, 0 as g,
           null::text as status, null::text as outcome
      from public.events e left join public.companies c on c.org_no = e.org_no
     where p_fag is null and e.created_at >= since and (p_fylke is null or c.fylke = p_fylke)
    union all
    select a.student_id, coalesce(c.fylke, '??'), coalesce(a.fag, 'Ikke oppgitt'),
           today - (a.created_at at time zone 'Europe/Oslo')::date,
           0, 0, 1,
           (a.status in ('intervju','ansatt','avslag') or a.outcome is not null)::int,
           (a.status = 'ansatt' or a.outcome is not distinct from 'fikk')::int,
           a.status, a.outcome
      from public.applications a left join public.companies c on c.org_no = a.org_no
     where a.created_at >= since and (p_fylke is null or c.fylke = p_fylke)
       and (p_fag is null or coalesce(a.fag, 'Ikke oppgitt') = p_fag)
  ), cur as (select * from u where age < p_days),
  tot as (
    select age < p_days as is_cur, jsonb_build_object(
      'students', count(distinct sid), 'views', case when p_fag is null then sum(v) end,
      'contacts', case when p_fag is null then sum(c) end,
      'apps', sum(a), 'replies', sum(r), 'got', sum(g)) as j
    from u group by 1
  ), ser as (
    select b.i, jsonb_build_object('d', today - p_days + 1 + b.i * w,
      'students', count(distinct sid), 'views', case when p_fag is null then coalesce(sum(v),0) end,
      'contacts', case when p_fag is null then coalesce(sum(c),0) end,
      'apps', coalesce(sum(a),0), 'replies', coalesce(sum(r),0), 'got', coalesce(sum(g),0)) as j
    from generate_series(0, p_days / w - 1) as b(i)
    left join cur on (p_days - 1 - cur.age) / w = b.i group by b.i
  ), fy_n as (select fy, count(distinct sid) as n from cur group by fy
  ), fy_g as (
    select case when n.n >= 5 then cur.fy else '' end as k, count(distinct sid) as n,
           sum(v) as v, sum(c) as c, sum(a) as a, sum(r) as r, sum(g) as g
      from cur join fy_n n on n.fy = cur.fy group by 1
  ), fag_n as (select fag, count(distinct sid) as n from cur where a = 1 group by fag
  ), fag_g as (
    select case when n.n >= 5 then cur.fag else '' end as k, count(distinct sid) as n,
           sum(a) as a, sum(r) as r, sum(g) as g
      from cur join fag_n n on n.fag = cur.fag where cur.a = 1 group by 1
  )
  select case
    when (p_fylke is not null or p_fag is not null)
         and (select count(distinct sid) from cur) < 5 then jsonb_build_object('few', true)
    else jsonb_build_object(
      'few', false,
      'now',  (select j from tot where is_cur),
      'prev', (select j from tot where not is_cur),
      'series', (select jsonb_agg(j order by i) from ser),
      'fylke', (select coalesce(jsonb_agg(case when n < 5 then jsonb_build_object('k', k, 'few', true)
          else jsonb_build_object('k', k, 'students', n, 'views', case when p_fag is null then v end,
               'contacts', case when p_fag is null then c end, 'apps', a, 'replies', r, 'got', g) end order by k), '[]') from fy_g),
      'fag', (select coalesce(jsonb_agg(case when n < 5 then jsonb_build_object('k', k, 'few', true)
          else jsonb_build_object('k', k, 'students', n, 'apps', a, 'replies', r, 'got', g) end order by k), '[]') from fag_g),
      'status', (select coalesce(jsonb_object_agg(status, n), '{}') from (select status, count(*) as n from cur where a = 1 group by 1) s),
      'outcome', (select coalesce(jsonb_object_agg(o, n), '{}') from (select coalesce(outcome, 'ingen') as o, count(*) as n from cur where a = 1 group by 1) s))
    end into res;
  return res;
end $$;

revoke all on function public.owner_stats(int, text, text) from public, anon;
grant execute on function public.owner_stats(int, text, text) to authenticated;

-- 3. James runs this once, in the Supabase SQL editor, after logging in one time
--    with an email code so that the user exists. Type the address there only:
--    the GitHub repo is public, so it must not be saved in this file.
-- insert into private.owners select id from auth.users where email = '<your address>' and not is_anonymous;
