# GT Race Control

A static browser-based GT racing dashboard published with GitHub Pages.

## Current features

- Global 2027 event selector for GT World Challenge Europe, America, Asia, and Australia.
- Date-based event selection: selects an event currently in its published event window, or the next upcoming event.
- Championship filter and event dropdown.
- Event-specific official calendar, entry-list, and live-page links.
- YouTube replay URL loading and one-click GTWorld live channel.
- No Adelaide race result, driver list, or lap chart is preloaded.

## Data and limitations

The initial 2027 calendar is stored in `data/calendar-2027.js`. Europe dates are taken from the official Europe calendar. America, Asia, and Australia dates are provisional where indicated in the dashboard. Review the regional calendars for changes:

- https://www.gt-world-challenge-europe.com/calendar
- https://www.gt-world-challenge-america.com/calendar
- https://www.gt-world-challenge-asia.com/calendar
- https://www.gt-world-challenge-australia.com/calendar

The dashboard links to official event entry lists and live pages. Driver, team, car number, class, session, and track-map data are not fabricated when they are not published.

**Direct live timing is not yet integrated.** The official GT World app provides detailed live timing, but SRO has not documented a public developer API for the dashboard to consume. A direct integration requires an authorized data feed or a documented public endpoint from SRO or the relevant timing provider. Until then, live timing opens the official event source rather than displaying invented positions.

## Publish

GitHub Pages deploys automatically on pushes to `main`. No API keys or secrets are required for the current static dashboard.
