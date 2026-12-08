-- GoalPulse: таблиці й правила доступу. Запусти один раз у Supabase → SQL Editor.
create table if not exists public.profiles (
  id uuid primary key references auth.users on delete cascade,
  nick text unique check (char_length(nick) between 2 and 24),
  created_at timestamptz default now()
);
create table if not exists public.picks (
  user_id uuid primary key references auth.users on delete cascade,
  picks jsonb not null default '{}'::jsonb check (pg_column_size(picks) < 30000),
  updated_at timestamptz default now()
);
create table if not exists public.fantasy (
  user_id uuid primary key references auth.users on delete cascade,
  h jsonb not null default '[]'::jsonb check (pg_column_size(h) < 30000),
  updated_at timestamptz default now()
);
create table if not exists public.myplayers (
  user_id uuid primary key references auth.users on delete cascade,
  list jsonb not null default '[]'::jsonb check (pg_column_size(list) < 30000),
  updated_at timestamptz default now()
);

alter table public.profiles  enable row level security;
alter table public.picks     enable row level security;
alter table public.fantasy   enable row level security;
alter table public.myplayers enable row level security;

-- Ніки, прогнози й фентезі-склади бачать усі (для таблиць лідерів), змінювати — лише свої
create policy "profiles read"   on public.profiles for select using (true);
create policy "profiles insert" on public.profiles for insert to authenticated with check (auth.uid() = id);
create policy "profiles update" on public.profiles for update to authenticated using (auth.uid() = id) with check (auth.uid() = id);
create policy "picks read"      on public.picks for select using (true);
create policy "picks insert"    on public.picks for insert to authenticated with check (auth.uid() = user_id);
create policy "picks update"    on public.picks for update to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "fantasy read"    on public.fantasy for select using (true);
create policy "fantasy insert"  on public.fantasy for insert to authenticated with check (auth.uid() = user_id);
create policy "fantasy update"  on public.fantasy for update to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id);
-- «Мої гравці» — особисто, бачить лише власник
create policy "myplayers own"   on public.myplayers for all to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id);

grant select on public.profiles, public.picks, public.fantasy to anon, authenticated;
grant insert, update on public.profiles, public.picks, public.fantasy to authenticated;
grant select, insert, update on public.myplayers to authenticated;
