-- Secure RPCs for GT Race Control friends and Watch Party invites.
-- Run after friends-and-invites.sql in Supabase SQL Editor.

create or replace function public.gtwc_send_friend_request(lookup_email text)
returns uuid
language plpgsql
security definer
set search_path = public
as $$
declare target_id uuid; request_id uuid;
begin
  if auth.uid() is null then raise exception 'Sign in first.'; end if;
  select user_id into target_id
  from public.gtwc_profiles
  where lower(email) = lower(trim(lookup_email))
    and user_id <> auth.uid()
  limit 1;
  if target_id is null then raise exception 'No account found for that email.'; end if;
  if exists (
    select 1 from public.gtwc_friend_requests
    where status = 'accepted'
      and ((from_user = auth.uid() and to_user = target_id)
        or (from_user = target_id and to_user = auth.uid()))
  ) then raise exception 'You are already friends.'; end if;
  if exists (
    select 1 from public.gtwc_friend_requests
    where status = 'pending' and from_user = target_id and to_user = auth.uid()
  ) then raise exception 'This person already sent you a request. Accept it below.'; end if;
  insert into public.gtwc_friend_requests(from_user,to_user,status)
  values(auth.uid(),target_id,'pending')
  on conflict(from_user,to_user) do update
    set status='pending', updated_at=now()
    where public.gtwc_friend_requests.status='declined'
  returning id into request_id;
  if request_id is null then raise exception 'A request is already pending.'; end if;
  return request_id;
end;
$$;

create or replace function public.gtwc_respond_friend_request(request_id uuid, decision text)
returns boolean
language plpgsql
security definer
set search_path = public
as $$
declare changed integer;
begin
  if auth.uid() is null then raise exception 'Sign in first.'; end if;
  if decision not in ('accepted','declined') then raise exception 'Invalid response.'; end if;
  update public.gtwc_friend_requests
    set status=decision, updated_at=now()
    where id=request_id and to_user=auth.uid() and status='pending';
  get diagnostics changed = row_count;
  if changed=0 then raise exception 'Request is no longer available.'; end if;
  return true;
end;
$$;

create or replace function public.gtwc_send_party_invite(friend_id uuid, room_code text)
returns uuid
language plpgsql
security definer
set search_path = public
as $$
declare invite_id uuid;
begin
  if auth.uid() is null then raise exception 'Sign in first.'; end if;
  if room_code !~ '^[A-Z0-9]{6}$' then raise exception 'Invalid room code.'; end if;
  if not exists (
    select 1 from public.gtwc_friend_requests f
    where f.status='accepted'
      and ((f.from_user=auth.uid() and f.to_user=friend_id)
        or (f.to_user=auth.uid() and f.from_user=friend_id))
  ) then raise exception 'Party invitations are limited to accepted friends.'; end if;
  insert into public.gtwc_party_invites(from_user,to_user,room_code,status,expires_at)
  values(auth.uid(),friend_id,room_code,'pending',now()+interval '10 minutes')
  returning id into invite_id;
  return invite_id;
end;
$$;

create or replace function public.gtwc_respond_party_invite(invite_id uuid, decision text)
returns table(room_code text)
language plpgsql
security definer
set search_path = public
as $$
declare selected_code text;
begin
  if auth.uid() is null then raise exception 'Sign in first.'; end if;
  if decision not in ('accepted','declined') then raise exception 'Invalid response.'; end if;
  update public.gtwc_party_invites
    set status=decision
    where id=invite_id and to_user=auth.uid()
      and status='pending' and expires_at>now()
    returning gtwc_party_invites.room_code into selected_code;
  if selected_code is null then raise exception 'Invitation has expired or is no longer available.'; end if;
  return query select selected_code;
end;
$$;

revoke all on function public.gtwc_send_friend_request(text) from public;
revoke all on function public.gtwc_respond_friend_request(uuid,text) from public;
revoke all on function public.gtwc_send_party_invite(uuid,text) from public;
revoke all on function public.gtwc_respond_party_invite(uuid,text) from public;
grant execute on function public.gtwc_send_friend_request(text) to authenticated;
grant execute on function public.gtwc_respond_friend_request(uuid,text) to authenticated;
grant execute on function public.gtwc_send_party_invite(uuid,text) to authenticated;
grant execute on function public.gtwc_respond_party_invite(uuid,text) to authenticated;

-- Allow authenticated clients to read only rows permitted by the RLS policies.
grant select on public.gtwc_friend_requests to authenticated;
grant select on public.gtwc_party_invites to authenticated;


-- Show incoming friend requests with the sender's public profile details.
-- The SECURITY DEFINER function returns only requests addressed to the caller.
create or replace function public.gtwc_list_incoming_friend_requests()
returns table(id uuid, from_user uuid, display_name text, avatar_url text)
language sql
security definer
set search_path = public
as $
  select f.id, f.from_user, p.display_name, p.avatar_url
  from public.gtwc_friend_requests f
  left join public.gtwc_profiles p on p.user_id = f.from_user
  where auth.uid() is not null
    and f.to_user = auth.uid()
    and f.status = 'pending'
  order by f.created_at desc;
$;

revoke all on function public.gtwc_list_incoming_friend_requests() from public;
grant execute on function public.gtwc_list_incoming_friend_requests() to authenticated;

-- Clients use the validated RPCs above, not direct table writes.
revoke insert, update, delete on public.gtwc_friend_requests from authenticated;
revoke insert, update, delete on public.gtwc_party_invites from authenticated;
