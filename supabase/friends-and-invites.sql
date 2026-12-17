-- GT Race Control: friends and Watch Party invitations
-- Run this entire script once in Supabase Dashboard -> SQL Editor.
-- It stores account email addresses privately and exposes lookup only by exact email.

create table if not exists public.gtwc_profiles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  email text not null unique,
  display_name text not null default 'Racer',
  avatar_url text,
  created_at timestamptz not null default now()
);

create table if not exists public.gtwc_friend_requests (
  id uuid primary key default gen_random_uuid(),
  from_user uuid not null references auth.users(id) on delete cascade,
  to_user uuid not null references auth.users(id) on delete cascade,
  status text not null default 'pending' check (status in ('pending','accepted','declined')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint gtwc_friend_request_not_self check (from_user <> to_user),
  constraint gtwc_friend_request_unique unique (from_user, to_user)
);

create table if not exists public.gtwc_party_invites (
  id uuid primary key default gen_random_uuid(),
  from_user uuid not null references auth.users(id) on delete cascade,
  to_user uuid not null references auth.users(id) on delete cascade,
  room_code text not null check (room_code ~ '^[A-Z0-9]{6}$'),
  status text not null default 'pending' check (status in ('pending','accepted','declined','expired')),
  created_at timestamptz not null default now(),
  expires_at timestamptz not null default (now() + interval '10 minutes'),
  constraint gtwc_party_invite_not_self check (from_user <> to_user)
);

create index if not exists gtwc_friend_requests_to_status on public.gtwc_friend_requests(to_user,status);
create index if not exists gtwc_friend_requests_from_status on public.gtwc_friend_requests(from_user,status);
create index if not exists gtwc_party_invites_to_status on public.gtwc_party_invites(to_user,status,expires_at);

alter table public.gtwc_profiles enable row level security;
alter table public.gtwc_friend_requests enable row level security;
alter table public.gtwc_party_invites enable row level security;

drop policy if exists "Users can read their own profile" on public.gtwc_profiles;
create policy "Users can read their own profile" on public.gtwc_profiles
for select to authenticated using (user_id = auth.uid());

drop policy if exists "Users can read their friend requests" on public.gtwc_friend_requests;
create policy "Users can read their friend requests" on public.gtwc_friend_requests
for select to authenticated using (from_user = auth.uid() or to_user = auth.uid());

drop policy if exists "Users can send friend requests" on public.gtwc_friend_requests;
create policy "Users can send friend requests" on public.gtwc_friend_requests
for insert to authenticated with check (from_user = auth.uid() and status = 'pending');

drop policy if exists "Recipients can respond to friend requests" on public.gtwc_friend_requests;
create policy "Recipients can respond to friend requests" on public.gtwc_friend_requests
for update to authenticated using (to_user = auth.uid()) with check (to_user = auth.uid());

drop policy if exists "Users can read their party invitations" on public.gtwc_party_invites;
create policy "Users can read their party invitations" on public.gtwc_party_invites
for select to authenticated using (from_user = auth.uid() or to_user = auth.uid());

drop policy if exists "Friends can send party invitations" on public.gtwc_party_invites;
create policy "Friends can send party invitations" on public.gtwc_party_invites
for insert to authenticated with check (
  from_user = auth.uid()
  and status = 'pending'
  and exists (
    select 1 from public.gtwc_friend_requests f
    where f.status = 'accepted'
      and ((f.from_user = auth.uid() and f.to_user = gtwc_party_invites.to_user)
        or (f.to_user = auth.uid() and f.from_user = gtwc_party_invites.to_user))
  )
);

drop policy if exists "Recipients can respond to party invitations" on public.gtwc_party_invites;
create policy "Recipients can respond to party invitations" on public.gtwc_party_invites
for update to authenticated using (to_user = auth.uid()) with check (to_user = auth.uid());


-- Return only the caller's accepted friends and their public display details.
create or replace function public.gtwc_list_friends()
returns table(user_id uuid, display_name text, avatar_url text)
language sql
security definer
set search_path = public
as $$
  select p.user_id, p.display_name, p.avatar_url
  from public.gtwc_friend_requests f
  join public.gtwc_profiles p
    on p.user_id = case when f.from_user = auth.uid() then f.to_user else f.from_user end
  where f.status = 'accepted'
    and (f.from_user = auth.uid() or f.to_user = auth.uid())
  order by lower(p.display_name);
$$;
revoke all on function public.gtwc_list_friends() from public;
grant execute on function public.gtwc_list_friends() to authenticated;

-- Keep the profile directory private. This RPC reveals a profile only when the
-- caller supplies that account's exact email address.
create or replace function public.gtwc_find_user_by_email(lookup_email text)
returns table(user_id uuid, email text, display_name text, avatar_url text)
language sql
security definer
set search_path = public
as $$
  select p.user_id, p.email, p.display_name, p.avatar_url
  from public.gtwc_profiles p
  where auth.uid() is not null
    and lower(p.email) = lower(trim(lookup_email))
    and p.user_id <> auth.uid()
  limit 1;
$$;

revoke all on function public.gtwc_find_user_by_email(text) from public;
grant execute on function public.gtwc_find_user_by_email(text) to authenticated;

create or replace function public.gtwc_sync_profile()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.gtwc_profiles(user_id,email,display_name,avatar_url)
  values (
    new.id,
    lower(coalesce(new.email,'')),
    coalesce(new.raw_user_meta_data->>'full_name', new.raw_user_meta_data->>'name', split_part(coalesce(new.email,'racer'),'@',1)),
    coalesce(new.raw_user_meta_data->>'avatar_url', new.raw_user_meta_data->>'picture')
  )
  on conflict (user_id) do update set
    email = excluded.email,
    display_name = excluded.display_name,
    avatar_url = excluded.avatar_url;
  return new;
end;
$$;

drop trigger if exists gtwc_auth_user_profile on auth.users;
create trigger gtwc_auth_user_profile
after insert or update of email, raw_user_meta_data on auth.users
for each row execute function public.gtwc_sync_profile();

-- Backfill accounts that already exist.
insert into public.gtwc_profiles(user_id,email,display_name,avatar_url)
select id, lower(email),
  coalesce(raw_user_meta_data->>'full_name', raw_user_meta_data->>'name', split_part(coalesce(email,'racer'),'@',1)),
  coalesce(raw_user_meta_data->>'avatar_url', raw_user_meta_data->>'picture')
from auth.users
where email is not null
on conflict (user_id) do update set
  email = excluded.email,
  display_name = excluded.display_name,
  avatar_url = excluded.avatar_url;

do $$
begin
  alter publication supabase_realtime add table public.gtwc_friend_requests;
exception when duplicate_object then null;
end $$;

do $$
begin
  alter publication supabase_realtime add table public.gtwc_party_invites;
exception when duplicate_object then null;
end $$;
