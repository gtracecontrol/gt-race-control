-- GT Race Control usernames
-- Run this entire script once in Supabase Dashboard -> SQL Editor.
-- Existing Google accounts keep their sign-in; each user claims a public username.

alter table public.gtwc_profiles add column if not exists username text;
create unique index if not exists gtwc_profiles_username_lower_unique
  on public.gtwc_profiles (lower(username)) where username is not null;

create or replace function public.gtwc_set_username(requested_username text)
returns text language plpgsql security definer set search_path = public as $$
declare clean_username text;
begin
  if auth.uid() is null then raise exception 'Sign in first.'; end if;
  clean_username := lower(trim(both '@' from trim(requested_username)));
  if clean_username !~ '^[a-z0-9_]{3,20}$' then raise exception 'Usernames must be 3-20 characters and use only letters, numbers, or underscores.'; end if;
  update public.gtwc_profiles set username=clean_username where user_id=auth.uid();
  if not found then raise exception 'Your profile is not ready yet. Refresh and try again.'; end if;
  return clean_username;
exception when unique_violation then raise exception 'That username is already taken. Try another one.';
end;
$$;

create or replace function public.gtwc_get_my_profile()
returns table(username text, display_name text, avatar_url text)
language sql security definer set search_path = public as $$
 select p.username,p.display_name,p.avatar_url from public.gtwc_profiles p where p.user_id=auth.uid();
$$;

drop function if exists public.gtwc_send_friend_request(text);
create or replace function public.gtwc_send_friend_request(lookup_username text)
returns uuid language plpgsql security definer set search_path = public as $$
declare target_id uuid; request_id uuid;
begin
 if auth.uid() is null then raise exception 'Sign in first.'; end if;
 select user_id into target_id from public.gtwc_profiles where lower(username)=lower(trim(both '@' from trim(lookup_username))) and user_id<>auth.uid() limit 1;
 if target_id is null then raise exception 'No GT Race Control user found with that username.'; end if;
 if exists(select 1 from public.gtwc_friend_requests where status='accepted' and ((from_user=auth.uid() and to_user=target_id) or (from_user=target_id and to_user=auth.uid()))) then raise exception 'You are already friends.'; end if;
 if exists(select 1 from public.gtwc_friend_requests where status='pending' and from_user=target_id and to_user=auth.uid()) then raise exception 'This person already sent you a request. Accept it below.'; end if;
 insert into public.gtwc_friend_requests(from_user,to_user,status) values(auth.uid(),target_id,'pending')
 on conflict(from_user,to_user) do update set status='pending',updated_at=now() where public.gtwc_friend_requests.status='declined'
 returning id into request_id;
 if request_id is null then raise exception 'A request is already pending.'; end if;
 return request_id;
end;
$$;

drop function if exists public.gtwc_list_friends();
create or replace function public.gtwc_list_friends()
returns table(user_id uuid,username text,avatar_url text)
language sql security definer set search_path = public as $$
 select p.user_id,p.username,p.avatar_url from public.gtwc_friend_requests f
 join public.gtwc_profiles p on p.user_id=case when f.from_user=auth.uid() then f.to_user else f.from_user end
 where f.status='accepted' and (f.from_user=auth.uid() or f.to_user=auth.uid()) order by lower(p.username);
$$;

drop function if exists public.gtwc_list_incoming_friend_requests();
create or replace function public.gtwc_list_incoming_friend_requests()
returns table(id uuid,from_user uuid,username text,avatar_url text)
language sql security definer set search_path = public as $$
 select f.id,f.from_user,p.username,p.avatar_url from public.gtwc_friend_requests f
 left join public.gtwc_profiles p on p.user_id=f.from_user
 where auth.uid() is not null and f.to_user=auth.uid() and f.status='pending' order by f.created_at desc;
$$;

create or replace function public.gtwc_list_incoming_party_invites()
returns table(id uuid,room_code text,expires_at timestamptz,username text,avatar_url text)
language sql security definer set search_path = public as $$
 select i.id,i.room_code,i.expires_at,p.username,p.avatar_url from public.gtwc_party_invites i
 left join public.gtwc_profiles p on p.user_id=i.from_user
 where auth.uid() is not null and i.to_user=auth.uid() and i.status='pending' and i.expires_at>now() order by i.created_at desc;
$$;

revoke all on function public.gtwc_set_username(text) from public;
revoke all on function public.gtwc_get_my_profile() from public;
revoke all on function public.gtwc_send_friend_request(text) from public;
revoke all on function public.gtwc_list_friends() from public;
revoke all on function public.gtwc_list_incoming_friend_requests() from public;
revoke all on function public.gtwc_list_incoming_party_invites() from public;
grant execute on function public.gtwc_set_username(text) to authenticated;
grant execute on function public.gtwc_get_my_profile() to authenticated;
grant execute on function public.gtwc_send_friend_request(text) to authenticated;
grant execute on function public.gtwc_list_friends() to authenticated;
grant execute on function public.gtwc_list_incoming_friend_requests() to authenticated;
grant execute on function public.gtwc_list_incoming_party_invites() to authenticated;
