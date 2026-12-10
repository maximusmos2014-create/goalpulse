-- GoalPulse: лічильник відвідувачів (запусти один раз у Supabase → SQL Editor → Run)
create table if not exists public.visitors (
  vid text primary key check (vid ~ '^[a-z0-9]{16,40}$'),
  user_id uuid references auth.users(id) on delete set null,
  first_seen timestamptz not null default now(),
  last_seen timestamptz not null default now()
);
alter table public.visitors enable row level security;
-- без політик: напряму таблицю ніхто не читає й не змінює, лише через функції нижче

create or replace function public.gp_visit(p_vid text) returns void
language plpgsql security definer set search_path = public as $$
begin
  if p_vid is null or p_vid !~ '^[a-z0-9]{16,40}$' then return; end if;
  insert into public.visitors(vid, user_id) values (p_vid, auth.uid())
  on conflict (vid) do update
    set last_seen = now(),
        user_id = coalesce(public.visitors.user_id, excluded.user_id);
end $$;

create or replace function public.gp_stats() returns json
language sql stable security definer set search_path = public as $$
  select json_build_object(
    'total',  (select count(*) from public.visitors),
    'guests', (select count(*) from public.visitors where user_id is null),
    'reg',    (select count(*) from public.profiles),
    'day',    (select count(*) from public.visitors where last_seen > now() - interval '24 hours')
  )
$$;

revoke all on function public.gp_visit(text) from public;
revoke all on function public.gp_stats() from public;
grant execute on function public.gp_visit(text) to anon, authenticated;
grant execute on function public.gp_stats() to anon, authenticated;
