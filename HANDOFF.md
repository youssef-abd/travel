# Travel app: handoff (read this first, then CLAUDE.md)

Personal cross-Europe price tool for ONE user (Youssef, Lyon). Public repo `youssef-abd/travel`, hosted at https://travelsearch-7ro.pages.dev (Cloudflare Pages + D1 `travel`). Last updated 2026-12-22.

## 1. What it is, in four features

1. **Search page**: one trip (from, to, date) -> every seller (trains, buses, carpools, flights) in parallel, rows merged by trip. Cloud runs on GitHub Actions (`trip.yml`).
2. **Saved trips**: a trip with dates, re-checked hourly (`watch.yml`), price sparkline.
3. **Cheap-trip alerts** (no dates): `route` alert (A -> B) or `explore` alert (only A, "pepites"). Always ROUND trips, 2-4 nights, next 45 days. A cheap one becomes a `deal` and a Web Push.
4. **Map** of Europe: bubbles = cities, typical return price, side panel per mode (bus, flight, train not scanned yet).
Plus a **circuit breaker** that pauses sellers that keep failing.

### Page layout (changed 2026-12-22, hosted only)
`app/index.html` is one file with four views switched by `go(view)` and the URL hash: **Search** (home: only the search form, results, and a banner when a source needs him), **Watching** `#watch` (deals right now, saved trips, alerts with a collapsed "New alert"), **Map** `#map` (opens the map on first visit), **Settings** `#settings` via the gear (notifications on/off + status of every source with reset). Mobile: fixed bottom tab bar; desktop: pill tabs under the logo. The Watch this trip button sits in the results bar (after a search), not on the form. Old hashes still work: `#deals`/`#alerts` -> Watching, `#srcs` -> Settings (push notifications link to them). Local mode (localhost) shows only Search.

## 2. Architecture (one picture)

```
page (app/index.html)  --x-key-->  Pages Functions (web/functions/api/*)  <--> D1 `travel`
                                         |  dispatch with ONLY a job id (repo is public)
                                         v
                              GitHub Actions (.github/workflows/*)  --x-runner--> /api/push, /api/scout, /api/health
                                         |
                              cloud/*.py  (Scrapling stealth browser, curl_cffi)
```

Rule that shapes everything: **the repo is public**. Trips, searches, prices history, cookies, keys never go into commits, workflow inputs, job names or logs. Runner steps are silenced (`> /dev/null 2>&1`), matrices carry indices only, task lists live in D1 `secrets` (`ftasks`).

### Auth
- `x-key` = ACCESS_KEY (page -> Worker). Local copy `web/.access_key` (gitignored).
- `x-runner` = RUNNER_SECRET (runner -> Worker; also a GitHub repo secret). `HOSTED_URL` = repo variable.
- `GH_TOKEN` = fine-grained PAT (Actions write, this repo only), Pages secret only.
- `VAPID_KEYS` = `{jwk,pub}` Pages secret only (no local copy; if lost, regenerate and every phone re-subscribes).
- Pages secrets apply only after `bash web/deploy.sh` (+~20 s).
- A secret scan of all 93 commits on 2026-12-22 found none (only variable names in code/docs).

## 3. Files

| Area | Files |
|---|---|
| Page | `app/index.html` (single file: search, saved trips, alerts panel, deals list, map, sources strip), `app/pwa/` (manifest, sw.js, icons), `app/logos/`, `app/map.json` |
| Local mode | `start.cmd` -> `app/server.py` (:8790), `app/flixbus.py`, `trainline.py`, `checkmybus.py`, `chrome.py`, `cloud.py` |
| Worker | `web/functions/api/`: `start job plan push` (search), `watch tick` (saved trips), `alerts scout sub _deals _notify _push` (alerts), `map`, `health _health` (breaker), `secret`, `_job _lib` |
| DB | `web/schema.sql` (jobs, results, usage, secrets, watches, history, timing, alerts, scanned, usual, deals, subs, health). Apply: `cd web && npx wrangler d1 execute travel --remote --file schema.sql` |
| Sellers | `cloud/engine.py` (SOURCES), `hosted.py` (plan/run/finish), adapters `opodo raileurope omio ouigo bahn sncf blablacar checkmybus edreams skyscanner`, `airports.py`, `omio_ids.json` |
| Scouts | `cloud/scout.py` (Flixbus), `cloud/fscout.py` (eDreams round trips), `cloud/health.py` (breaker client) |
| Map build | `scripts/build_eumap.py <countries.geojson>` -> `app/map.json` |
| Workflows | `trip.yml` search, `watch.yml` hourly, `scout.yml` bus scout (every 3 h), `flights_scout.yml` (01:40/09:40/17:40 UTC), probes: `flights.yml omio_capture.yml probe.yml replay.yml scrapling.yml obscura.yml search.yml` |
| Tests | `node web/test/deals.test.mjs`, `push.test.mjs`, `health.test.mjs` |

## 4. Deploy and run

- Deploy: `bash web/deploy.sh` (copies page, logos, PWA, map, then `wrangler pages deploy`).
- Run a workflow: `gh workflow run scout.yml` / `flights_scout.yml`; watch with `gh run watch <id>`.
- Commits: use HIS GitHub no-reply identity `git -c user.name="Youssef Abdelmoumene" -c user.email="175399475+youssef-abd@users.noreply.github.com"` (NEVER `travel-probe <noreply@users.noreply.github.com>`: GitHub lists that address as a contributor called `noreply`; his request 2026-12-28). Message ends with the Co-Authored-By line. History was rewritten that day (see CLAUDE.md), so old commit ids no longer exist.
- Housekeeping: downloads/screenshots only in `Travel/.tmp/<name>/`, deleted right after reading. (`Travel/dl` and `Travel/dl2` are old leftovers, not mine to delete unasked.)

## 5. Alerts: how a deal is decided

- Bus scout: Flixbus API, 8 threads, 12 of ~45 candidate cities per run (rotating), cheapest ride per day. Flight scout: eDreams round-trip cards on Fridays 2/4/6 weeks ahead, 3 nights clamped to the alert range, 8 of 24 destinations per run.
- `_deals.js` pairs outbound + return in the nights window and judges the TOTAL. Constants: RATIO 0.65, MIN_HIST 6 scans, COLD_PER_HOUR 1.5 EUR per bus hour before history.
- Route alert: under the user's max price OR <= 0.65 x usual. Explore bus: <= cap AND (<= 0.65 x usual, or cold rule). Explore flight: <= 2 x cap AND (<= 0.65 x usual, or <= cap before history).
- "usual" = median of past scan medians over 30 days, needs 6 scans (about 2-3 days).
- Push: max 3 a day, none 22:00-08:00 Paris, no repeat at the same price. Flight rows are stored under the destination + " (flight)".
- Live alert: explore, Lyon, 2-4 nights, cap 50.

## 6. Circuit breaker (`_health.js`, `health.js`, `cloud/health.py`)

Per source: `closed` -> `open` (paused) or `needs_you`.
- Error classes: **blocked** (Cloudflare/captcha pages): 1 h doubling to 24 h. **transient**: 10 min to 2 h. **needs_you** (BlaBlaCar session expired etc.): stays until he acts (14 d). **benign** (no route, unknown city): ignored.
- A burst of reports within 600 s counts as ONE incident. A failure right after a success is ignored.
- After the cooldown only ONE probe task runs. Each 2 spaced successes lower the step by 1, so a source that just recovered does not jump back to short waits.
- 15% jitter. Fresh `bbc_session.cmd` upload clears BlaBlaCar's needs_you.
- Used by: `hosted.py plan/run` (skips paused sellers, shows "Paused ... next try in X h" chip), `scout.py`, `fscout.py`. Page: `#srcs` strip above results with a reset link per source (`DELETE /api/health?src=`).
- Compared with job-watcher (Mednj): that one only widens a request gap on 429 and recovers after 8 successes (max 120 s). This one pauses whole sources for hours, tells blocks from glitches, and probes once.
- Verified: 15 unit checks; live scout run reported flixbus ok (`/api/health` shows `closed`). NOT verified live: a real paused -> probe -> closed cycle (would need a seller to fail).

## 7. Map (`#mapsec`, `/api/map`)

**Ported from Joreva's map (2026-12-22, `joreva/public/app.js` ~459-790 + `app.css` ~244-295, ~465-503; look there first when changing it).** The Map tab opens a full-screen overlay (`.mapbox`, `body.mapopen`), Close/Esc goes back to Search. Same mechanics: `MP` state, `mapSet/mapGo/mapStep` animated viewBox (rAF, 0.08 s time constant, reduced motion = instant), anchored zoom, pointer drag with momentum glide, two-finger pinch, Ctrl+wheel, double-click zoom, bubbles with constant on-screen size, merging of overlapping bubbles (cheapest price + "+N"), collision-free labels, keyboard (Enter/Space), glass panel on the left (desktop) or bottom sheet (<=720 px, the svg then takes the top half). Differences: the view aspect follows the stage (`mapA()`), `mapBox` keeps the target clear of the desktop panel, and the selected city draws road/rail/flight lines under the bubbles. Old description: SVG country outlines + city bubbles, drag, Ctrl+wheel, pinch, +/-/fit. Bubble = typical return price of the cheapest mode, green = current deal. Side panel per city: bus (Flixbus), flight (eDreams), train "not scanned yet": usual price, cheapest seen, one-way time, direct or changes, scans. Add a city: add it to `COORDS` in `scripts/build_eumap.py` (lon/lat, no geocoder), rebuild `app/map.json`, redeploy; the key function `cityKey` must stay identical in Python and JS.

### Map routes (added 2026-12-22)
`scripts/build_routes.py [origin]` writes `app/routes.json`: for each destination a real **road** path (OSRM public demo, OpenStreetMap data, 1.5 s between requests, run rarely) and a **great-circle arc** (flights). Only origin `lyon` is built; add another origin by running it with that key (61 requests). The page draws the road in amber for the bus and the arc in dashed blue for the flight on the selected city. **Rail (green)** comes from Transitous (public MOTIS planner, api.transitous.org, GTFS timetables): main station of each city via its geocoder (`scripts/stations.json`), best of 6 itineraries (shortest, max 14 h) on a Tuesday morning, walking legs dropped; also gives scheduled minutes and number of changes shown in the panel. Coverage is partial: 38 of 61 from Lyon; Milan, Rome, Venice, Florence, Genoa, Madrid, Lisbon, Porto, Seville, Budapest, Krakow, Copenhagen, Athens and others have NO timetable found (missing data, not 'no trains'). Times are schedule estimates (Lyon-Paris shows 2h18 with 2 'changes' because the planner splits trips into legs). Prices for trains still not scanned. Ferry legs (Palma, Marrakech) come from OSRM's ferry edges.

### Trip dedup (2026-12-22, `app/index.html` between `/* DEDUP START */` and `/* DEDUP END */`)
One row per trip across sellers. Rows merge when the modes are compatible, the station names do not clearly differ, and departure is within 2 min and arrival within 3 min, or both carry the same train number (then 10/15 min). Different train numbers never merge; bus, train, plane and carpool never merge with each other. Times are compared as local `YYYY-MM-DDTHH:MM` (offset suffix ignored). Per seller the lowest price wins, changes = the larger count. The row shows the station names and an "N sellers" badge. Tests: `node web/test/dedup.test.mjs` (synthetic rows only, the repo is public).
- **Mode is never guessed.** CheckMyBus rows carry `transportMedium` (0 bus stop, 1 train station, 5 airport) which `cloud/checkmybus.py` maps to bus/train/plane; any other value stays `other` and shows under All only (flights by label as before). The old "1.4 x fastest train" speed rule was removed.
- **Stations**: rows may carry `from` / `to`. Filled by CheckMyBus, Flixbus, BlaBlaCar, SNCF, DB (`Von:`/`Nach:`), Ouigo and eDreams (IATA codes). NOT filled (no data seen): Omio (blocked from the cloud), Opodo/Go Voyages, Rail Europe, Skyscanner; those merge on time alone. Station words ignore generic words and the searched city (`words()`), and `ALIAS` joins names of one station (Roissy = Charles-de-Gaulle, Marne-la-Vallee = Chessy). Planes skip the station check (code vs name). To teach a new alias, add it to `ALIAS` and a test.
- On a real Lyon-Paris day: 277 trips under the old exact-time rule became about 216, 37 of them with several sellers.
- Known gap: Flixbus "after midnight" rides of the next date are listed in the same day (same time of day can appear twice); not changed.

### DB price rule (2026-12-22, `cloud/bahn.py fare()`)
Only offer prices count (`2. Klasse, 78,99 €` lines, else a price alone on its line). Before, the minimum of every euro amount on the detail page was used, and "Vor erstem Reisetag fuer 10,00 € stornierbar" (a cancellation fee) made Lyon-Muenchen show 10 EUR instead of 78.99. Test: `python cloud/test_bahn_fare.py`. Old stored results from before 2026-12-22 still hold such prices. Detail pages with no or a very low price are kept in `res_bahn.txt` (after `DETAIL`) for checks.

### Sources panel (Settings, 2026-12-22)
`loadHealth()` in `app/index.html` draws one card per source (logo from `app/logos/`, what it sells, state, plain-English reason, pause level 1-5 bar, reset button), problems first, with a summary line ("9 of 12 working"). State classes are `sw` (amber) and `sr` (red): do NOT name them `w` or `r`, `.w` is the page wrapper. Data: `GET /api/health` (`last_ok`, `kind`, `step`, `until`, `reason`).

### Logo
`app/pwa/logo.svg` (amber route between two stops on the dark tile), favicon, PWA icons and header mark all use it; PNGs were drawn with PIL (see git history of this file's commit for the generator code, or redraw from the SVG).

### Health notifications (added 2026-12-22)
`health.js` pushes on state changes only: paused (with reason + cooldown), still failing after a test search (with next try), back, needs you. Quiet hours 22:00-08:00 Paris apply except needs-you. Text builder `healthNote` is unit tested.

## 8. Known limits and open items

- **Phone push never tested**: open the page on the phone (iPhone: Share -> Add to Home Screen first), "Turn on notifications on this device", "Send a test notification".
- **Omio blocked** from cloud IPs by Cloudflare ("Sorry, you have been blocked"); not bypassed. Options: retry later, capture from PC, or accept (its trains also come via Opodo, Go Voyages, Rail Europe, DB, CheckMyBus).
- **Intermittent sellers, measured (2026-12-30)**: 4 runner runs x (DB, SNCF, Rail Europe, Skyscanner, CheckMyBus) gave 19 of 20 jobs OK (SNCF the one failure), so these sources work most of the time and fail in bursts. SNCF later failed 4 of 14 runs; the screenshot of two failures is SNCF's own page 'Access is temporarily restricted' that replaces the form mid-flow (a block, not a selector bug): the adapter now waits 4 s after a timed-out click, finds that page and reports a block (also an HTTP 403/429 on the home page); the calendar is opened until the day button is really visible. BlaBlaCar mint: 10 of 12 ok; the 2 failures were one runner IP where BlaBlaCar showed its DataDome frame `geo.captcha-delivery.com` (a click then fails with 'would have landed elsewhere <iframe>'): now reported as BLOCKED, nothing clicked. CheckMyBus: one more plain visit after 30 s when the first answer is empty. DB: place API retries back off 8 s then 25 s. **Watchdog**: a seller job that runs over 11 minutes reports a timeout and exits (`cloud/hosted.py run`), and `trip.yml`/`search.yml` search jobs have `timeout-minutes: 15`; before this a Skyscanner job hung for over an hour and `finish` (which waits for every seller) would not have run. Checks that stay blocked are NOT bypassed (no proxies, no spoofing outside BlaBlaCar). Do not fire many runs at one seller in a burst: 14 SNCF runs in 30 minutes tripped its breaker.
- **Reliability round (2026-12-30)**: **Omio** `missing_param departure_fk` cause found with a diagnosis run: the page re-renders its hidden fields after hydration and can blank them between our fill and the submit, so `cloud/omio.py` now copies the page form's fields into a FRESH form element (our ids and date in it) and submits that; 6 of 6 runner runs gave 5 rows, hosted search 6 rows (before: failed about 1 run in 3). **Kiwi**: the "another currency" error in the health card was a stale message from an old version; USD pages are converted since 2026-12-23. **BlaBlaCar mint**: waits 25 s for the departure field and reloads once before failing (one run saw "selector finds nothing"); hosted run with a deleted `bbc_runner` re-minted and gave 35 rows. **Retried flight sites** (probe, 2026-12-30): easyJet (3 guessed links), lastminute flights and Liligo were wrong links (404 / "Oups"), not blocks; Jetcost redirects a deep link to its home page (needs its form); Wizz Air loads and has a `farechart` API but shows no Lyon-Barcelona flights; none built. **TrainPal buses**: `tripTab=bus` is ignored (the page runs the train search), `/bus-tickets` is 404, the train list holds no buses; not built, buses are covered by Flixbus, Tictactrip, CheckMyBus, BlaBlaCar.
- **BlaBlaCar fully in the cloud (2026-12-27, owner's exception to the no-spoofing rule, BlaBlaCar ONLY)**: `cloud/blablacar.py` tries, in order, the runner-minted session (D1 secret `bbc_runner`), the PC capture (`bbc`, now optional), then mints a fresh one on the runner with `cloud/bbc_mint.py` (patched Firefox `invisible-playwright`, installed only inside the blablacar job of `trip.yml`, never vendored: PolyForm Noncommercial, personal use is fine). The mint fills the real search form like a person, captures the trip/search call + cookies + the place-search call, stores it with `impersonate:"firefox"` (replay must use Firefox TLS; Chrome TLS with these cookies = 403) and `pair` (the cities it was minted for: same pair needs no place search). It NEVER clicks or solves a check: if a DataDome frame shows it raises `BLOCKED` and the breaker cools down. Runners may POST only `bbc_runner` to `/api/secret` (x-runner). Verified 2026-12-27: probe 3 jobs x 2 mints, 6 of 6 minted, replay 200, place search for Barcelona/Milan/Berlin/Paris 200 with a runner-minted session; hosted Lyon-Paris search with no PC session: BlaBlaCar 23 rows, breaker closed. Session lifetime still UNMEASURED (`t` in the stored JSON; check with `SELECT datetime(t...)`/age when it first expires). Risk: BlaBlaCar can change its checks any day; PC `bbc_session.cmd` still works as a fallback.
- **BlaBlaCar (WORKS since 2026-12-22)**: capture with `bbc_session.cmd` (real Chrome; after the search BlaBlaCar shows a check on the RESULTS page, he passes it by hand, the script waits up to 4 min and never touches it; a cookie-preferences panel is closed with its own X). Uploaded session replayed from a runner: Lyon-Paris 27 Dec gave 10 BlaBlaCar Bus rows (22.99 EUR). Session lifetime unknown: when the chip says 'session expired' (breaker state needs_you, he gets a push), rerun bbc_session.cmd. Scrapling does NOT bypass its DataDome check (see SCRAPING_METHODS.md).
- **Rail Europe** (2026-12-22): the home page sometimes renders blank from the runner, so no search form; the adapter now says so instead of a JS null error. **Go Voyages / Opodo** are intermittent (same company; one can return 'no trains' while the other returns 6 for the same route/day). **Skyscanner** 'no flights' on Lyon-Paris / Lyon-Marseille is a genuine empty result (no direct flights).
- **Trainline in the cloud**: not possible with what we have. BlaBlaCar's replay works because its cookie is not IP-bound; Trainline's DataDome cookie is (replay from a runner = 403), and Scrapling stealth from a runner gets 'Acces temporairement restreint' (IP-level block). Untried options need a decision: self-hosted runner / Tailscale via his PC (not cloud), or a paid residential proxy. Its trains mostly overlap SNCF, Ouigo, Omio, DB, which are covered.
- **SNCF Connect** shows "Access is temporarily restricted" after a few clicks (reported, never clicked through). **Trainline** blocked on cloud IPs (local only, DataDome).
- **Never solve captchas / bot checks automatically**, never use harvested credentials, do not hammer sites (home IP was flagged 2026-12-18).
- Flight "everywhere" sources failed: Skyscanner robot check, Azair "not able to answer", Ryanair farfnd has no Lyon fares (works for MRS).
- Trains in alerts and the map: BUILT 2026-12-30 (see the bullet right below). Rail Europe candidates not used.
- Flight windows are a sample (3 Fridays), cheaper dates can be missed. Return leg of an eDreams round trip can be a train.
- GitHub disables scheduled workflows after 60 days without repo activity.
- Pre-history weeks: deals come only from the cap / cold rule; expect real deals after about 3 days.

## 9. How to extend

- **New destination city (bus)**: add its French name to `CANDIDATES` in `cloud/scout.py`, plus `COORDS` for the map.
- **New flight destination**: add to `DESTS` in `cloud/fscout.py` and the city -> IATA in `cloud/airports.py`.
- **New seller**: adapter in `cloud/`, register in `engine.SOURCES`, `hosted.SELLERS`, `job.js`; breaker works automatically (raise `RuntimeError("BLOCKED: ...")` for block pages).
- **Trains in the deal alerts (2026-12-30)**: `cloud/tscout.py`, second step of `scout.yml` (after the Flixbus scout, `if: always()`, silent). One call to Tictactrip's OPEN price calendar (`api.tictactrip.eu/priceCalendar/range?originId=&destinationId=&start=&end=`, city ids from `/cities/autocomplete/`, up to 200 days per call) gives the cheapest TRAIN of each day (`trip.cheapestByMode.train`, cents); a destination costs 2 calls (there, back). Day fares are posted in the bus scout's shape with `train:true`; the Worker (`scout.js`) stores them under `"<dest> (train)"`, pairs them with `pairs()` and judges with `judge(..., "train")` (explore: under twice the max price AND 35 % under usual, or with no history under the max price = 'cheap train'; route: under his price or 35 % under usual). Time / dep / arr are only known on days when the cheapest ride overall is the train itself, else blank. Explore rotates 15 of 46 names (`DESTS`, each name checked to resolve to THAT city: 'Bale', 'Genes', 'Monaco', 'Valence Espagne' once resolved to a wrong town, so the list uses Tictactrip's own spellings: Bâle, Gênes, Berne...). Circuit breaker key `ttcal` (own key so a blocked Tictactrip SEARCH does not stop deals; named in health.js, not shown as a card in the sources strip, but pause / back pushes work). Map: `map.js` now returns mode `train`, the route card shows 'Train (Tictactrip)' with usual price. Deals panel says 'return · train'. First real run: 15 destinations in ~45 s, 12 train deals (18-49 EUR return, cold rule), 0 pushed because no phone is subscribed yet (`subs` 0). Not verified: prices against the booking page itself, a real push. Test: `node web/test/deals.test.mjs`.
- **Next features he announced**: richer map (more modes, direct-only filter, per-seller route averages, other origins), more flight sources, airline logos.

## 10. TrainPal (added 2026-12-22)
Seller `trainpal`: `cloud/trainpal.py` + `cloud/trainpal_ids.json` (city spelling -> station code; add a city by typing it slowly in the home page's To box on a runner and reading the `queryStations` prefix answer, see `probe/trainpal_ids.py`). Direct deep link only, no typing before the search (typing triggers its slider puzzle; never solved). Rows: mode train, label = train brands (INOUI, OUIGO, Frecciarossa, TER...). Verified in the cloud on 3 routes; NOT yet seen in a full hosted search through the page.

## 11. Tictactrip and Trenitalia (added 2026-12-22)
Sellers `tictactrip` (`cloud/tictactrip.py`, live city ids, results link + `search-async` JSON, Turnstile left alone via `solve_cf=False`) and `trenitalia` (`cloud/trenitalia.py` + `trenitalia_ids.json`, direct webshop link, 'Suivant' paging). Details in CLAUDE.md. Verified in the cloud only (engine.py runs), NOT yet through a full hosted search. Logos `app/logos/tictactrip.png|trenitalia.png` (Trenitalia's was an SVG rendered to 96 px with Playwright).


### Watching tab redesign (2026-12-23)
Order: notification prompt (only while off, in context) -> status chips -> Deals right now -> Your trips -> Deal alerts. Cards `.tc` (title + price, meta row `.tmeta`, one primary action, quiet Stop/Remove); empty states carry an action; alert form `.alf2` has a One route / Anywhere switch (To only for a route), inline validation, hidden behind `+ New alert` once an alert exists (open when none). `renderAlerts()` renders banner, chips, deals and alerts; `renderWatches()` the trips. The old Add-alert button had no `data-a`, so it never fired: fixed. Settings still holds the notification controls (`#notif`).

## 12. Flight sellers added 2026-12-23
See the "More flight sellers" bullet in CLAUDE.md. Files: `cloud/kiwi.py`, `cloud/kiwi_slugs.json`, `cloud/ryanair.py`, `cloud/googleflights.py` (engine only, blocked from runner IPs), probes `probe/flights2_probe.py`. Registered like every seller (engine, hosted SELLERS, job.js, health.js, app/cloud.py, search.yml, page SELL/KIND/DEFT/KIND-label, logos). Verified hosted: Kiwi 11 rows and Ryanair 4 rows on Barcelone-Londres 12 Feb 2027. Not verified: Kiwi row links (they open its results page, untested by hand), the new logos on screen, Kiwi when the runner region returns dollars (conversion path written, not seen live).

- Omio form fill (2026-12-27): the page can rebuild its hidden fields after hydration (2 of 3 runs answered missing_param departure_fk). cloud/omio.py now fills them, reads them back, waits 2 s and re-checks before submitting, and tries 3 times. Lyon-Paris +10 days: 5 rows in 3 of 3 runner runs (was 1 of 3). Breaker state is untouched.
