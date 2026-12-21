-- Statistically Speaking: accounts, saved Real or Fake? streaks and the Stat of the Day mailing list.
-- Paste this whole file into Supabase > SQL Editor > New query, and press Run. Safe to run again.

-- One row per account. Created automatically when someone signs up.
create table if not exists public.profiles (
  id          uuid primary key references auth.users on delete cascade,
  email       text not null,
  sotd_email  boolean not null default true,        -- receives the Stat of the Day email
  rof_date    text,                                  -- last Real or Fake? day played (YYYY-M-D, the player's local date)
  rof_pick    smallint,
  rof_ok      boolean,
  rof_streak  integer not null default 0,
  rof_best    integer not null default 0,
  rof_played  integer not null default 0,
  rof_correct integer not null default 0,
  unsub_token uuid not null default gen_random_uuid() unique,
  created_at  timestamptz not null default now()
);

-- Each person can read and change only their own row, and only the game and email columns.
alter table public.profiles enable row level security;
drop policy if exists "read own profile" on public.profiles;
create policy "read own profile" on public.profiles for select to authenticated using (auth.uid() = id);
drop policy if exists "update own profile" on public.profiles;
create policy "update own profile" on public.profiles for update to authenticated using (auth.uid() = id) with check (auth.uid() = id);
revoke all on public.profiles from anon, authenticated;
grant select (id, email, sotd_email, rof_date, rof_pick, rof_ok, rof_streak, rof_best, rof_played, rof_correct, created_at) on public.profiles to authenticated;
grant update (sotd_email, rof_date, rof_pick, rof_ok, rof_streak, rof_best, rof_played, rof_correct) on public.profiles to authenticated;

-- New account -> profile row (keeps the "email me" choice made on the sign-up form).
create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.profiles (id, email, sotd_email)
  values (new.id, new.email, coalesce((new.raw_user_meta_data ->> 'sotd_email')::boolean, true))
  on conflict (id) do nothing;
  return new;
end $$;
drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert on auth.users for each row execute function public.handle_new_user();

-- Keep the stored address in step if someone changes their email.
create or replace function public.handle_email_change() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  update public.profiles set email = new.email where id = new.id;
  return new;
end $$;
drop trigger if exists on_auth_user_email on auth.users;
create trigger on_auth_user_email after update of email on auth.users for each row execute function public.handle_email_change();

-- Unsubscribe link in every email (works without signing in).
create or replace function public.unsubscribe(token uuid) returns boolean
language plpgsql security definer set search_path = '' as $$
declare n integer;
begin
  update public.profiles set sotd_email = false where unsub_token = token;
  get diagnostics n = row_count;
  return n > 0;
end $$;
revoke all on function public.unsubscribe(uuid) from public;
grant execute on function public.unsubscribe(uuid) to anon, authenticated;

-- "Delete my account" button.
create or replace function public.delete_my_account() returns void
language plpgsql security definer set search_path = '' as $$
begin
  delete from auth.users where id = auth.uid();
end $$;
revoke all on function public.delete_my_account() from public;
grant execute on function public.delete_my_account() to authenticated;

-- Mailing list for the nightly job: confirmed addresses only. Only the server key can call it.
create or replace function public.sotd_recipients() returns table (email text, unsub_token uuid)
language sql security definer set search_path = '' as $$
  select p.email, p.unsub_token from public.profiles p join auth.users u on u.id = p.id
  where p.sotd_email and u.email_confirmed_at is not null;
$$;
revoke all on function public.sotd_recipients() from public;
grant execute on function public.sotd_recipients() to service_role;

-- One send per day, even if the nightly job runs twice.
create table if not exists public.email_log (day text primary key, sent integer not null default 0, sent_at timestamptz not null default now());
alter table public.email_log enable row level security;
revoke all on public.email_log from anon, authenticated;
grant all on public.email_log to service_role;
