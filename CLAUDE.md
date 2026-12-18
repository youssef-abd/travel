# Travel: one place to search trains, buses and carpools from France

Personal tool (only the owner, from Lyon). Goal: stop looping Omio -> Trainline -> buses -> BlaBlaCar. Private repo `youssef-abd/travel`. Memory note: `travel-search-app.md` (all probe results and gotchas, read it first).

- `start.cmd` -> local page http://localhost:8790 (`app/server.py`, one request per source, results fill in as each answers).
- `app/flixbus.py` open API. `app/trainline.py` needs a DataDome session captured from real Chrome (`app/chrome.py`, own profile under %LOCALAPPDATA%\travel-app), cached in `app/state/` (gitignored). `app/checkmybus.py` drives a real Chrome page (reCAPTCHA) and reads the JSON of POST /api/search + /api/open (~25 s, ~65 results Lyon-Barcelona). BlaBlaCar, SNCF, DB, Omio, Ouigo adapters are NOT in the app yet.
- `probe/` = throwaway tests that found how each site can be read; `.github/workflows/` = cloud probes (Scrapling works there for SNCF, DB, Omio, Ouigo; Trainline is blocked on cloud IPs).
- Rules: never try to solve a captcha automatically (the Chrome window stays open for the owner); do not hammer the sites (repeated probing got his home IP flagged by DataDome on 2026-12-18); never use harvested site credentials (Ouigo's shared web login was refused).

- Cloud-proven sellers (Scrapling, see memory `travel-search-app.md` rounds 12-14): SNCF Connect, DB, Omio, Ouigo (calendar), Rail Europe (dollars only), Opodo + Go Voyages (euros, link-driven), European Sleeper (departures only, no Lyon). Reminder to wire them in: `PENDING.md` item 2b at the workspace root.
