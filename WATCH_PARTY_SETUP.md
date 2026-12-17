# Watch Party setup

Watch Party uses Supabase Realtime for room presence and playback messages, plus Google sign-in so each participant's Google profile photo can be shown.

## 1. Create a Supabase project

1. Create a free project at https://supabase.com/dashboard.
2. Open Project Settings -> API.
3. Copy the Project URL and the anon / publishable key.
4. Edit `party-config.js` in this repository and paste those two values into `supabaseUrl` and `supabaseAnonKey`.
5. Do not use the `service_role` key. The browser must only receive the public anon / publishable key.

## 2. Enable Google sign-in

1. In Supabase, open Authentication -> Providers -> Google and enable it.
2. Create a Google OAuth client in Google Cloud Console.
3. Add the Supabase callback URL shown in the Google provider settings as an authorized redirect URI in Google Cloud.
4. Paste the Google client ID and client secret into the Supabase Google provider settings.
5. In Supabase Authentication -> URL Configuration, add this site URL to the allowed redirect URLs:
   `https://gtracecontrol.github.io/gt-race-control/`
6. Save the provider settings.

## 3. Enable private Realtime channels

In Supabase SQL Editor, run:

```sql
create policy "Authenticated users can receive watch party messages"
on realtime.messages
for select
to authenticated
using (true);

create policy "Authenticated users can send watch party messages"
on realtime.messages
for insert
to authenticated
with check (true);
```

The app uses private channels. Only signed-in users can connect. The room code is the invitation token, so only share it with people you want in the room.

## 4. Enable Friends and direct invitations

After the original `supabase/friends-and-invites.sql` script has completed successfully, run `supabase/friends-and-invites-rpcs.sql` in the Supabase SQL Editor. This adds validated database functions for sending/responding to friend requests and sending/responding to party invitations. The dashboard uses these functions rather than direct table writes.

Friends are found by exact Google account email. Both users must sign in to the dashboard at least once so their profiles are created. Online status is shown only while a friend has the dashboard open and signed in.

## 5. Publish and test

1. Commit the updated `party-config.js` values to the repository.
2. Wait for GitHub Pages to deploy.
3. Open the dashboard, click Watch Party, and sign in with Google.
4. Create a room, then have another signed-in user join with the six-character code.
5. Load a YouTube video as host. Play, pause, seek, and video selection should follow on the other connected browsers.

## Current behavior and limits

- Maximum room size is 4 people, including the host.
- The room creator is the host. Host playback and video selection are broadcast to the room.
- Guests' local playback changes are corrected back to the host's state.
- Everyone plays the video directly from YouTube in their own browser. The party feature does not relay video.
- Google profile photos are shown when the Google account exposes a photo; otherwise initials are used.
- The current GTWorld Live channel is an ordinary YouTube live iframe rather than the controllable IFrame Player API instance, so synchronized controls are intended for videos loaded through the dashboard's normal YouTube video loader.
- The current room code is a short-lived invitation secret, not a permanent account or room system. Leaving the room disconnects that browser; an empty room disappears from active presence.

## Security note

Realtime room membership is based on authenticated Supabase sessions and possession of the room code. The SQL policies above permit authenticated users to use Realtime channels; do not publish room codes publicly. For a larger public deployment, add server-side room creation, expiry, join throttling, and host authorization before increasing the room size.

## 6. Enable watch XP and levels

Run `supabase/watch-xp.sql` in Supabase Dashboard -> SQL Editor after the existing Friends and Watch Party SQL scripts. This adds account-persistent XP fields and the RPCs used by the dashboard.

- Each completed minute of normal YouTube playback awards 10 XP.
- XP is only counted while the embedded YouTube player reports that the video is playing. Paused videos, buffering, and the GTWorld live-channel iframe do not count.
- The account XP ring and detailed progress appear after signing in.
- Level thresholds are cumulative: 1,000, 2,500, 4,500, 7,000, 10,000, 13,500, 17,500, 22,000, and 27,000 XP for Levels 2 through 10.
- The Cinnamoroll fly-by bonus is enabled by default. Once an account has at least 20 watched minutes, a rare fly-by may appear. Clicking it awards 500 XP. The database enforces a 20-minute reward cooldown and checks eligibility again when clicked.
- The bonus can be disabled in Profile & Preferences.

### Enable the admin XP reset button

The reset control is hidden unless the profile is marked as an admin. In Supabase SQL Editor, replace the email below with the Google email used for your club account:

```sql
update public.gtwc_profiles
set is_admin = true
where email = 'YOUR_GOOGLE_EMAIL';
```

The admin reset button then appears in Profile & Preferences and resets your own XP, watched minutes, and bonus cooldown. Do not mark another account as an admin unless you intend to grant it this testing control.

The XP Activity list in Profile & Preferences shows the latest 50 XP awards. TEST FLY-BY triggers the animation and awards +500 XP when clicked, using the same 20-minute cooldown as the regular Cinnamoroll bonus. Its award is recorded separately as a test fly-by entry., including the video title for watch-time XP and the Cinnamoroll bonus entry. Use REFRESH to reload the list. TEST FLY-BY previews the animation without granting XP. The updated SQL creates the private activity table and RPC used by the list.

The browser reports completed playback minutes to Supabase, and the database rate-limits awards to one per account every 55 seconds. This prevents rapid repeat calls, but it is not a tamper-proof proof-of-playback system.
