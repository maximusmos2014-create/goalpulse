-- GoalPulse: VIP-тарифи й платежі LiqPay. Застосовано в Supabase (міграція vip_payments).
create table if not exists public.premium (
  user_id uuid primary key references auth.users on delete cascade,
  tier smallint not null check (tier between 1 and 3),
  expires_at timestamptz not null,
  updated_at timestamptz default now()
);
create table if not exists public.payments (
  order_id text primary key,
  user_id uuid not null references auth.users on delete cascade,
  plan smallint not null check (plan between 1 and 3),
  amount integer not null,
  status text not null default 'created',
  raw jsonb,
  created_at timestamptz default now()
);
alter table public.premium enable row level security;
alter table public.payments enable row level security;
create policy "premium read" on public.premium for select using (true);
grant select on public.premium to anon, authenticated;
-- payments: без політик. Доступ лише з серверних функцій (service role).
