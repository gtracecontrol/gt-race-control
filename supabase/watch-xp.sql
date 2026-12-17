-- Brycky Secret Club: watch XP, levels, Cinnamoroll bonus, and admin reset.
-- Run once in Supabase Dashboard -> SQL Editor after the existing Watch Party setup.
-- XP is stored on the signed-in account, not in browser storage.

alter table public.gtwc_profiles
  add column if not exists watch_xp bigint not null default 0,
  add column if not exists watch_minutes bigint not null default 0,
  add column if not exists last_watch_xp_at timestamptz,
  add column if not exists cinnamoroll_enabled boolean not null default true,
  add column if not exists last_cinnamoroll_bonus_at timestamptz,
  add column if not exists is_admin boolean not null default false;

-- Extend the existing private profile RPC with XP fields.
drop function if exists public.gtwc_get_my_profile();
create function public.gtwc_get_my_profile()
returns table(
  username text,
  display_name text,
  avatar_url text,
  watch_xp bigint,
  watch_minutes bigint,
  cinnamoroll_enabled boolean,
  last_cinnamoroll_bonus_at timestamptz,
  is_admin boolean
)
language sql
security definer
set search_path = public
as $$
  select p.username,p.display_name,p.avatar_url,p.watch_xp,p.watch_minutes,
         p.cinnamoroll_enabled,p.last_cinnamoroll_bonus_at,p.is_admin
  from public.gtwc_profiles p
  where p.user_id=auth.uid();
$$;

-- Award exactly 10 XP for one completed minute. The database enforces a
-- 55-second minimum between awards for the same account.
create or replace function public.gtwc_award_watch_minute()
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare current_profile public.gtwc_profiles%rowtype;
begin
  if auth.uid() is null then raise exception 'Sign in first.'; end if;

  update public.gtwc_profiles
     set watch_xp=watch_xp+10,
         watch_minutes=watch_minutes+1,
         last_watch_xp_at=now()
   where user_id=auth.uid()
     and (last_watch_xp_at is null or last_watch_xp_at <= now()-interval '55 seconds')
  returning * into current_profile;

  if not found then
    select * into current_profile from public.gtwc_profiles where user_id=auth.uid();
    if not found then raise exception 'Your profile is not ready yet.'; end if;
    return jsonb_build_object(
      'awarded',false,
      'watch_xp',current_profile.watch_xp,
      'watch_minutes',current_profile.watch_minutes
    );
  end if;

  return jsonb_build_object(
    'awarded',true,
    'watch_xp',current_profile.watch_xp,
    'watch_minutes',current_profile.watch_minutes
  );
end;
$$;

create or replace function public.gtwc_set_cinnamoroll_enabled(enabled boolean)
returns boolean
language plpgsql
security definer
set search_path = public
as $$
begin
  if auth.uid() is null then raise exception 'Sign in first.'; end if;
  update public.gtwc_profiles set cinnamoroll_enabled=enabled where user_id=auth.uid();
  if not found then raise exception 'Your profile is not ready yet.'; end if;
  return enabled;
end;
$$;

-- The client only shows a rare fly-by after 20 watched minutes. The database
-- independently verifies eligibility and enforces a 20-minute reward cooldown.
create or replace function public.gtwc_claim_cinnamoroll_bonus()
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare current_profile public.gtwc_profiles%rowtype;
begin
  if auth.uid() is null then raise exception 'Sign in first.'; end if;

  update public.gtwc_profiles
     set watch_xp=watch_xp+500,
         last_cinnamoroll_bonus_at=now()
   where user_id=auth.uid()
     and cinnamoroll_enabled=true
     and watch_minutes>=20
     and (last_cinnamoroll_bonus_at is null or last_cinnamoroll_bonus_at<=now()-interval '20 minutes')
  returning * into current_profile;

  if not found then
    return jsonb_build_object('awarded',false);
  end if;

  return jsonb_build_object(
    'awarded',true,
    'watch_xp',current_profile.watch_xp,
    'watch_minutes',current_profile.watch_minutes,
    'last_cinnamoroll_bonus_at',current_profile.last_cinnamoroll_bonus_at
  );
end;
$$;

-- Admin-only self-reset for testing. Set is_admin=true for your own profile
-- manually in Supabase SQL Editor before the button appears in Profile settings.
create or replace function public.gtwc_admin_reset_my_xp()
returns boolean
language plpgsql
security definer
set search_path = public
as $$
begin
  if auth.uid() is null then raise exception 'Sign in first.'; end if;
  update public.gtwc_profiles
     set watch_xp=0,
         watch_minutes=0,
         last_watch_xp_at=null,
         last_cinnamoroll_bonus_at=null
   where user_id=auth.uid() and is_admin=true;
  if not found then raise exception 'Admin access is required.'; end if;
  return true;
end;
$$;

revoke all on function public.gtwc_get_my_profile() from public;
revoke all on function public.gtwc_award_watch_minute() from public;
revoke all on function public.gtwc_set_cinnamoroll_enabled(boolean) from public;
revoke all on function public.gtwc_claim_cinnamoroll_bonus() from public;
revoke all on function public.gtwc_admin_reset_my_xp() from public;

grant execute on function public.gtwc_get_my_profile() to authenticated;
grant execute on function public.gtwc_award_watch_minute() to authenticated;
grant execute on function public.gtwc_set_cinnamoroll_enabled(boolean) to authenticated;
grant execute on function public.gtwc_claim_cinnamoroll_bonus() to authenticated;
grant execute on function public.gtwc_admin_reset_my_xp() to authenticated;

-- To enable the testing reset button for your own account, run this once
-- while signed into Supabase as the project owner. Replace the email:
-- update public.gtwc_profiles set is_admin=true where email='YOUR_GOOGLE_EMAIL';
