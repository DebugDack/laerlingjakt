-- Lærlingjakt: anonymous visit counter. Safe to run again.
-- Stores only: day, page group, source, and a number. No ids, cookies, addresses or browser details.
begin;
create schema if not exists private;
create table if not exists private.visits(
  day date not null, page text not null, src text not null, n int not null default 0,
  primary key(day, page, src));
alter table private.visits enable row level security;   -- no policies: nobody reads it through the API
revoke all on private.visits from public, anon, authenticated;

-- Called by teller.js. Unknown values become 'annet'. Each row stops at 50 000 a day.
create or replace function public.count_visit(p_page text, p_src text) returns void
language sql volatile security definer set search_path = '' as $$
  insert into private.visits as v (day, page, src, n)
  values ((now() at time zone 'Europe/Oslo')::date,
    case when p_page in ('app','fagside','bedrift') then p_page else 'annet' end,
    case when p_src in ('direkte','google','tiktok','snapchat','instagram','facebook','klasse','skole','annonse','sok') then p_src else 'annet' end, 1)
  on conflict (day, page, src) do update set n = v.n + 1 where v.n < 50000;
$$;
revoke all on function public.count_visit(text, text) from public;
grant execute on function public.count_visit(text, text) to anon, authenticated;

-- Totals for the owner's stats page.
create or replace function public.owner_visits(p_days int default 30) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare today date := (now() at time zone 'Europe/Oslo')::date;
begin
  if not exists (select 1 from private.owners o where o.user_id = (select auth.uid())) then
    raise exception 'Ingen tilgang' using errcode = '42501';
  end if;
  if p_days is null or p_days not in (30, 91, 364) then raise exception 'Ugyldig periode'; end if;
  return jsonb_build_object(
    'since', (select min(day) from private.visits),
    'today', (select coalesce(sum(n), 0) from private.visits where day = today),
    'total', (select coalesce(sum(n), 0) from private.visits where day > today - p_days),
    'src', (select coalesce(jsonb_agg(jsonb_build_object('k', src, 'n', s) order by s desc, src), '[]')
              from (select src, sum(n) as s from private.visits where day > today - p_days group by src) x),
    'page', (select coalesce(jsonb_agg(jsonb_build_object('k', page, 'n', s) order by s desc, page), '[]')
              from (select page, sum(n) as s from private.visits where day > today - p_days group by page) x));
end $$;
revoke all on function public.owner_visits(int) from public, anon;
grant execute on function public.owner_visits(int) to authenticated;
commit;
select case when to_regclass('private.visits') is not null
  and has_function_privilege('anon', 'public.count_visit(text,text)', 'execute')
  and not has_function_privilege('anon', 'public.owner_visits(int)', 'execute')
  and not has_table_privilege('anon', 'private.visits', 'select')
  and not has_table_privilege('authenticated', 'private.visits', 'select')
  then 'ALL OK' else 'CHECK FAILED' end as result;
