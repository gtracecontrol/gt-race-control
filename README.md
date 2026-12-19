# GT Race Control

A static browser-based GT racing dashboard published with GitHub Pages.

## Current features

- Global 2027 event selector for GT World Challenge Europe, America, Asia, and Australia.
- Date-based event selection: selects an event currently in its published event window, or the next upcoming event.
- Championship filter and event dropdown.
- Event-specific official calendar, entry-list, and live-page links.
- YouTube replay URL loading and one-click GTWorld live channel.
- Searchable video library with full races and highlights from GT World Challenge Europe, America, Asia, and Australia, plus GT4 Europe and GT4 America.
- Cached YouTube video duration and view-count metadata, refreshed by scheduled archive sync.
- No Adelaide race result, driver list, or lap chart is preloaded.

## Data and limitations

The 2027 calendar is stored in `data/calendar-2027.js`. Historical 2025 and 2026 videos are identified using their own season and event-specific metadata, not by borrowing dates from the 2027 calendar. Europe dates are taken from the official Europe calendar. America, Asia, and Australia dates are provisional where indicated in the dashboard. Review the regional calendars for changes:

- https://www.gt-world-challenge-europe.com/calendar
- https://www.gt-world-challenge-america.com/calendar
- https://www.gt-world-challenge-asia.com/calendar
- https://www.gt-world-challenge-australia.com/calendar

The dashboard links to official event entry lists and live pages. GTWC driver directories are mapped to specific event videos and seasons. GT4 video archives are included, but GT4 event-specific driver directories are not yet integrated. Driver, team, car number, class, session, and track-map data are not fabricated when they are not published.

**Direct live timing is not yet integrated.** The official GT World app provides detailed live timing, but SRO has not documented a public developer API for the dashboard to consume. A direct integration requires an authorized data feed or a documented public endpoint from SRO or the relevant timing provider. Until then, live timing opens the official event source rather than displaying invented positions.

## Publish

GitHub Pages deploys automatically on pushes to `main`. No API keys or secrets are required for the current static dashboard.


## 2025 driver directory

- The broadcast remains the source for live positions and timing. The dashboard does not calculate or imitate live timing.
- The driver directory displays the selected video's event entry list, grouped by car, with car number, team, manufacturer/model, overall entry class, driver names, driver category, and nationality.
- The first verified event dataset is the 2025 GT World Challenge Europe Monza Endurance Cup entry list (59 cars / 177 driver slots), sourced from the official SRO entry-list PDF posted 30 May 2025.
- Dataset: `data/entries/2025-monza.js`. The Monza full-race library item loads this dataset automatically.
- Driver category codes: P = Platinum, G = Gold, S = Silver, B = Bronze. These are separate from the car's overall entry class.
- Additional 2025 event lists should be added as separate event-specific datasets. Do not reuse a season-wide lineup when an event-specific list exists, because driver lineups can change between rounds.


## Watch Party

The dashboard includes a lightweight Watch Party interface with room codes, Google profile avatars, a four-person limit, and host-led YouTube playback synchronization. It requires a Supabase project and Google sign-in provider. Follow [WATCH_PARTY_SETUP.md](WATCH_PARTY_SETUP.md) and populate `party-config.js` before creating rooms.

## DTM video library (feature branch)

DTM is being added as a separate championship option inside the GT Race Control library. The DTM archive uses the official DTM YouTube channel and the existing shared Brycky player, playback synchronization, and Watch Party controls.

- Starter archive: `dtm-video-library.json`
- Official channel: https://www.youtube.com/@DTM
- Archive refresh script: `scripts/sync_dtm_video_library.py`
- The DTM library is grouped by season, event/circuit, and session type (races, qualifying/practice, and highlights).
- To refresh the archive locally, set `YOUTUBE_API_KEY` to a YouTube Data API v3 key and run `python scripts/sync_dtm_video_library.py`.
- The static-site build copies `dtm-video-library.json` into the deployed asset directory through `scripts/build_site.py`.

The DTM integration is intentionally isolated on `feature/dtm-racing-library`. Do not merge it into `main` until the owner has tested and approved it. The DTM sync script is separate from the production GTWC sync workflow and does not push to `main`.


## IMSA WeatherTech video library (feature branch)

IMSA WeatherTech is being added as a separate championship option. The archive is sourced from the verified IMSA Official YouTube channel and uses the existing Brycky player, playback synchronization, and Watch Party controls. This initial integration focuses on the WeatherTech SportsCar Championship, not every IMSA-sanctioned support series or documentary.

- Archive: `imsa-video-library.json`
- Official channel: https://www.youtube.com/@imsaofficial
- Archive refresh script: `scripts/sync_imsa_video_library.py`
- Library grouping: season, event/circuit, and session type (races, qualifying/practice, and highlights).
- Refresh locally with `YOUTUBE_API_KEY` set, then run `python scripts/sync_imsa_video_library.py`.
- The static-site build copies the IMSA archive into the deployed asset directory.

The IMSA integration is isolated on `feature/imsa-video-library`, which is based on the DTM feature branch. Do not merge it into `main` until DTM and IMSA have both been tested and approved. IMSA archive refreshes must remain on this feature branch and must never push to `main`.
