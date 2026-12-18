-- Brycky Secret Club: watch XP, levels, Cinnamoroll bonus, activity log, and admin reset.
-- Run in Supabase Dashboard -> SQL Editor after the existing Watch Party setup.

alter table public.gtwc_profiles
  add column if not exists watch_xp bigint not null default 0,
  add column if not exists watch_minutes bigint not null default 0,
  add column if not exists last_watch_xp_at timestamptz,
  add column if not exists cinnamoroll_enabled boolean not null default true,
  add column if not exists last_cinnamoroll_bonus_at timestamptz,
  add column if not exists last_test_flyby_at timestamptz,
  add column if not exists cinnamoroll_collection jsonb not null default '[]'::jsonb,
  add column if not exists cinnamoroll_collection_found jsonb not null default '{}'::jsonb,
  add column if not exists cinnamoroll_collection_month date not null default date_trunc('month',now())::date,
  add column if not exists cinnamoroll_collection_reset_version integer not null default 0,
  add column if not exists is_admin boolean not null default false,
  add column if not exists equipped_cinnamoroll text;

-- Ensure the mystery bonus is enabled by default, including on databases
-- where this column existed before the default was introduced.
alter table public.gtwc_profiles
  alter column cinnamoroll_enabled set default true;
update public.gtwc_profiles
   set cinnamoroll_enabled=true
 where cinnamoroll_enabled is false;

create table if not exists public.gtwc_xp_activity (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  xp_delta bigint not null,
  reason text not null check (reason in ('watch_minute','cinnamoroll_bonus','test_flyby')),
  source_title text,
  created_at timestamptz not null default now()
);
-- Existing installations keep the original CHECK constraint when the table already exists.
-- Refresh it explicitly so test fly-by awards are accepted on upgraded databases.
alter table public.gtwc_xp_activity
  drop constraint if exists gtwc_xp_activity_reason_check;
alter table public.gtwc_xp_activity
  add constraint gtwc_xp_activity_reason_check
  check (reason in ('watch_minute','cinnamoroll_bonus','test_flyby'));
create index if not exists gtwc_xp_activity_user_created_idx
  on public.gtwc_xp_activity(user_id,created_at desc);
alter table public.gtwc_xp_activity enable row level security;
revoke all on public.gtwc_xp_activity from anon, authenticated;

-- Automatic monthly collection resets are currently disabled.
-- Kept as a no-op so existing callers and deployments remain compatible.
create or replace function public.gtwc_maintain_monthly_cinnamoroll_collection()
returns void language plpgsql security definer set search_path=public as $
begin
  return;
end;
$;

drop function if exists public.gtwc_get_my_profile();
create function public.gtwc_get_my_profile()
returns table(username text,display_name text,avatar_url text,watch_xp bigint,watch_minutes bigint,cinnamoroll_enabled boolean,last_cinnamoroll_bonus_at timestamptz,is_admin boolean,cinnamoroll_collection jsonb,cinnamoroll_collection_found jsonb,last_test_flyby_at timestamptz,equipped_cinnamoroll text)
language plpgsql security definer set search_path=public as $$
begin
  return query
  select p.username,p.display_name,p.avatar_url,p.watch_xp,p.watch_minutes,p.cinnamoroll_enabled,p.last_cinnamoroll_bonus_at,p.is_admin,p.cinnamoroll_collection,p.cinnamoroll_collection_found,p.last_test_flyby_at,p.equipped_cinnamoroll
  from public.gtwc_profiles p where p.user_id=auth.uid();
end;
$$;

drop function if exists public.gtwc_award_watch_minute();
drop function if exists public.gtwc_award_watch_minute(text);
drop function if exists public.gtwc_award_watch_minute(text,numeric);
create function public.gtwc_award_watch_minute(p_video_title text default null,p_multiplier numeric default 1)
returns jsonb language plpgsql security definer set search_path=public as $$
declare current_profile public.gtwc_profiles%rowtype; awarded_xp bigint; safe_multiplier numeric;
begin
  if auth.uid() is null then raise exception 'Sign in first.'; end if;
  safe_multiplier:=greatest(1,least(3.5,coalesce(p_multiplier,1)));
  awarded_xp:=round(10*safe_multiplier)::bigint;
  update public.gtwc_profiles
     set watch_xp=watch_xp+awarded_xp,watch_minutes=watch_minutes+1,last_watch_xp_at=now()
   where user_id=auth.uid()
     and (last_watch_xp_at is null or last_watch_xp_at<=now()-interval '55 seconds')
  returning * into current_profile;
  if not found then
    select * into current_profile from public.gtwc_profiles where user_id=auth.uid();
    if not found then raise exception 'Your profile is not ready yet.'; end if;
    return jsonb_build_object('awarded',false,'watch_xp',current_profile.watch_xp,'watch_minutes',current_profile.watch_minutes);
  end if;
  insert into public.gtwc_xp_activity(user_id,xp_delta,reason,source_title)
  values(auth.uid(),awarded_xp,'watch_minute',
    case when safe_multiplier>1
      then '[WATCH PARTY BONUS '||trim(to_char(safe_multiplier,'FM9.0'))||'x] '||nullif(left(trim(coalesce(p_video_title,'')),260),'')
      else nullif(left(trim(coalesce(p_video_title,'')),300),'') end);
  return jsonb_build_object('awarded',true,'xp_delta',awarded_xp,'multiplier',safe_multiplier,
    'watch_xp',current_profile.watch_xp,'watch_minutes',current_profile.watch_minutes);
end;
$$;

drop function if exists public.gtwc_claim_test_flyby();
drop function if exists public.gtwc_claim_test_flyby(text);
create function public.gtwc_claim_test_flyby(p_collectible_id text)
returns jsonb language plpgsql security definer set search_path=public as $$
declare current_profile public.gtwc_profiles%rowtype; already_owned boolean;
begin
  if auth.uid() is null then raise exception 'Sign in first.'; end if;
  if p_collectible_id not in ('classic','angel','swing','carousel','cupcake','witch','teacup','flower','icecream','strawberry') then
    raise exception 'Unknown Cinnamoroll collectible.';
  end if;
  select coalesce(cinnamoroll_collection,'[]'::jsonb) @> jsonb_build_array(p_collectible_id)
    into already_owned from public.gtwc_profiles where user_id=auth.uid();
  update public.gtwc_profiles
     set watch_xp=watch_xp+500,last_test_flyby_at=null,
         cinnamoroll_collection_found=case
           when coalesce(cinnamoroll_collection,'[]'::jsonb) @> jsonb_build_array(p_collectible_id)
             then coalesce(cinnamoroll_collection_found,'{}'::jsonb)
           else coalesce(cinnamoroll_collection_found,'{}'::jsonb) || jsonb_build_object(p_collectible_id,now()) end,
         cinnamoroll_collection=case when coalesce(cinnamoroll_collection,'[]'::jsonb) @> jsonb_build_array(p_collectible_id)
           then coalesce(cinnamoroll_collection,'[]'::jsonb)
           else coalesce(cinnamoroll_collection,'[]'::jsonb) || jsonb_build_array(p_collectible_id) end
   where user_id=auth.uid()
  returning * into current_profile;
  insert into public.gtwc_xp_activity(user_id,xp_delta,reason,source_title)
  values(auth.uid(),500,'test_flyby','Cinnamoroll test fly-by');
  return jsonb_build_object('awarded',true,'new_collectible',not coalesce(already_owned,false),
    'collectible_id',p_collectible_id,'cinnamoroll_collection',current_profile.cinnamoroll_collection,
    'cinnamoroll_collection_found',current_profile.cinnamoroll_collection_found,
    'watch_xp',current_profile.watch_xp,'watch_minutes',current_profile.watch_minutes,
    'last_cinnamoroll_bonus_at',current_profile.last_cinnamoroll_bonus_at,
    'last_test_flyby_at',current_profile.last_test_flyby_at);
end;
$$;

create or replace function public.gtwc_set_equipped_cinnamoroll(p_collectible_id text)
returns text language plpgsql security definer set search_path=public as $equip$
declare selected_id text;
begin
  if auth.uid() is null then raise exception 'Sign in first.'; end if;
  if p_collectible_id is not null and p_collectible_id not in ('classic','cupcake','carousel','swing','witch','teacup','flower','icecream','strawberry') then
    raise exception 'Unknown Cinnamoroll collectible.';
  end if;
  update public.gtwc_profiles
     set equipped_cinnamoroll=p_collectible_id
   where user_id=auth.uid()
     and (p_collectible_id is null or coalesce(cinnamoroll_collection,'[]'::jsonb) @> jsonb_build_array(p_collectible_id))
  returning equipped_cinnamoroll into selected_id;
  if not found then raise exception 'You can only equip a Cinnamoroll you have found.'; end if;
  return selected_id;
end;
$equip$;

create or replace function public.gtwc_get_xp_log()
returns table(created_at timestamptz,xp_delta bigint,reason text,source_title text)
language sql security definer set search_path=public as $$
  select a.created_at,a.xp_delta,a.reason,a.source_title
  from public.gtwc_xp_activity a
  where a.user_id=auth.uid()
  order by a.created_at desc
  limit 50;
$$;

create or replace function public.gtwc_set_cinnamoroll_enabled(enabled boolean)
returns boolean language plpgsql security definer set search_path=public as $$
begin
  if auth.uid() is null then raise exception 'Sign in first.'; end if;
  update public.gtwc_profiles set cinnamoroll_enabled=enabled where user_id=auth.uid();
  if not found then raise exception 'Your profile is not ready yet.'; end if;
  return enabled;
end;
$$;

drop function if exists public.gtwc_claim_cinnamoroll_bonus();
drop function if exists public.gtwc_claim_cinnamoroll_bonus(text);
create function public.gtwc_claim_cinnamoroll_bonus(p_collectible_id text)
returns jsonb language plpgsql security definer set search_path=public as $$
declare current_profile public.gtwc_profiles%rowtype; already_owned boolean;
begin
  if auth.uid() is null then raise exception 'Sign in first.'; end if;
  if p_collectible_id not in ('classic','angel','swing','carousel','cupcake','witch','teacup','flower','icecream','strawberry') then
    raise exception 'Unknown Cinnamoroll collectible.';
  end if;
  select coalesce(cinnamoroll_collection,'[]'::jsonb) @> jsonb_build_array(p_collectible_id)
    into already_owned from public.gtwc_profiles where user_id=auth.uid();
  update public.gtwc_profiles
     set watch_xp=watch_xp+500,last_cinnamoroll_bonus_at=now(),
         cinnamoroll_collection_found=case
           when coalesce(cinnamoroll_collection,'[]'::jsonb) @> jsonb_build_array(p_collectible_id)
             then coalesce(cinnamoroll_collection_found,'{}'::jsonb)
           else coalesce(cinnamoroll_collection_found,'{}'::jsonb) || jsonb_build_object(p_collectible_id,now()) end,
         cinnamoroll_collection=case when coalesce(cinnamoroll_collection,'[]'::jsonb) @> jsonb_build_array(p_collectible_id)
           then coalesce(cinnamoroll_collection,'[]'::jsonb)
           else coalesce(cinnamoroll_collection,'[]'::jsonb) || jsonb_build_array(p_collectible_id) end
   where user_id=auth.uid() and cinnamoroll_enabled=true and watch_minutes>=20
     and (last_cinnamoroll_bonus_at is null or last_cinnamoroll_bonus_at<=now()-interval '20 minutes')
  returning * into current_profile;
  if not found then return jsonb_build_object('awarded',false,'reason','cooldown_or_disabled'); end if;
  insert into public.gtwc_xp_activity(user_id,xp_delta,reason,source_title)
  values(auth.uid(),500,'cinnamoroll_bonus','Cinnamoroll · '||case p_collectible_id
    when 'classic' then 'Happy Hop' when 'cupcake' then 'Cake Break'
    when 'carousel' then 'Balloon Ride' when 'swing' then 'Sky Pilot'
    when 'witch' then 'Little Wizard' when 'teacup' then 'Teacup Friends'
    when 'flower' then 'Flower Day' when 'icecream' then 'Ice Cream Treat'
    when 'strawberry' then 'Berry Dive' else 'Sticker' end);
  return jsonb_build_object('awarded',true,'new_collectible',not coalesce(already_owned,false),
    'collectible_id',p_collectible_id,'cinnamoroll_collection',current_profile.cinnamoroll_collection,
    'cinnamoroll_collection_found',current_profile.cinnamoroll_collection_found,
    'watch_xp',current_profile.watch_xp,'watch_minutes',current_profile.watch_minutes,
    'last_cinnamoroll_bonus_at',current_profile.last_cinnamoroll_bonus_at);
end;
$$;

drop function if exists public.gtwc_reset_my_progress();
create function public.gtwc_reset_my_progress()
returns boolean language plpgsql security definer set search_path=public as $$
begin
  if auth.uid() is null then raise exception 'Sign in first.'; end if;
  update public.gtwc_profiles
     set watch_xp=0,watch_minutes=0,last_watch_xp_at=null,
         last_cinnamoroll_bonus_at=null,last_test_flyby_at=null,equipped_cinnamoroll=null,
         cinnamoroll_collection='[]'::jsonb,cinnamoroll_collection_found='{}'::jsonb
   where user_id=auth.uid();
  if not found then raise exception 'Your profile is not ready yet.'; end if;
  delete from public.gtwc_xp_activity where user_id=auth.uid();
  return true;
end;
$$;

revoke all on function public.gtwc_get_my_profile() from public;
revoke all on function public.gtwc_award_watch_minute(text,numeric) from public;
revoke all on function public.gtwc_maintain_monthly_cinnamoroll_collection() from public;
revoke all on function public.gtwc_set_equipped_cinnamoroll(text) from public;
revoke all on function public.gtwc_get_xp_log() from public;
revoke all on function public.gtwc_set_cinnamoroll_enabled(boolean) from public;
revoke all on function public.gtwc_claim_cinnamoroll_bonus(text) from public;
revoke all on function public.gtwc_reset_my_progress() from public;
grant execute on function public.gtwc_get_my_profile() to authenticated;
grant execute on function public.gtwc_award_watch_minute(text,numeric) to authenticated;
grant execute on function public.gtwc_maintain_monthly_cinnamoroll_collection() to authenticated;
grant execute on function public.gtwc_set_equipped_cinnamoroll(text) to authenticated;
grant execute on function public.gtwc_get_xp_log() to authenticated;
grant execute on function public.gtwc_set_cinnamoroll_enabled(boolean) to authenticated;
grant execute on function public.gtwc_claim_cinnamoroll_bonus(text) to authenticated;
revoke all on function public.gtwc_claim_test_flyby(text) from public;
grant execute on function public.gtwc_claim_test_flyby(text) to authenticated;
grant execute on function public.gtwc_reset_my_progress() to authenticated;

-- Automatic monthly Cinnamoroll collection resets are disabled.
-- The collection and discovery dates remain until the user manually resets progress.
-- XP, watch minutes, and level are unaffected by collection maintenance.
--
-- Users can reset their own XP, watch minutes, collection, and activity from account settings.
