# Travel

One page that searches trains, buses, flights and carpools from about twenty sellers at once, merges the same trip into one row, and watches prices for you. It runs entirely in the cloud (Cloudflare Pages + D1 + GitHub Actions), so nothing needs to stay on at home.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.svg">
  <img src="docs/architecture-light.svg" alt="Architecture: the page calls Pages Functions, which store jobs in D1 and dispatch GitHub Actions runners. Runners read the sellers through one adapter per seller, and mint a BlaBlaCar session themselves. Scouts and an hourly watch feed the same API. Push notifications go back to the page." width="900">
</picture>

*Diagram made with [Archify](https://github.com/tt-a1i/archify) (Apache-2.0). Its source is [docs/architecture.archify.json](docs/architecture.archify.json); the two SVGs are exports of it.*

## What it does

| | |
|---|---|
| **Search** | Pick a route and dates. Each seller answers on its own and fills in as it finishes, with a live ticket per seller while it works. |
| **One row per trip** | The same train or flight from several sellers is merged on mode, stations, times and train number, with every seller's price kept in the row. |
| **Watching** | Save a trip and it is searched again every hour, with a price history. Save a route with no dates, or just a departure city, and get a push notification when a round trip is well below its usual price. |
| **Map** | A Europe map of the routes with typical prices, durations and changes per mode. |
| **Source health** | A circuit breaker pauses a seller that breaks, retries it gently, and sends a push saying what broke, what came back and what needs a person. |
| **PWA** | Installable on a phone; Web Push needs no app store. |

**Sellers (one adapter each in `cloud/`)**

- Buses and carpools: Flixbus, BlaBlaCar, CheckMyBus, Tictactrip
- Trains: DB, Ouigo, SNCF Connect, Omio, Rail Europe, TrainPal, Trenitalia, Opodo, Go Voyages
- Flights: eDreams, Skyscanner, Kiwi, Trip.com, Booking.com, Ryanair

Which ones answer on a given day depends on the breaker: several sellers show a robot check to cloud IPs from time to time.

## How a search runs

1. The page calls `/api/start` with the route and dates. The API stores the job in D1 and starts the `trip.yml` workflow with **only the job id**.
2. The runner fetches the trip from `/api/plan`, runs one job per seller, and pushes rows back to `/api/push`.
3. The page polls `/api/job` and fills in results as each seller answers.
4. A saved trip is searched again every hour (`watch.yml`) and keeps a price history.
5. Deal alerts need no dates: `scout.yml` (Flixbus, every 3 h) and `flights_scout.yml` (eDreams round trips, 3 times a day) post the cheapest fares. A fare well below the place's usual price becomes a Web Push notification, at most three a day and never at night.

## Design rules

- **Public repo, private trips.** Trip details, searches, price history and secrets live only in D1 or Pages secrets. Workflow inputs and logs carry a job id and nothing else, and runner steps are silenced.
- **Cloud first.** Everything runs on runners and Cloudflare. A step that needs a PC is only ever a fallback.
- **A seller that breaks is paused, not hammered.** The breaker backs off, tests one search before trusting the seller again, and reports it.
- **No check is ever solved by this code on the search path.** Sellers that block cloud IPs are paused instead of forced. No proxies, no IP rotation, no harvested credentials.
- **One exception: BlaBlaCar.** Its pages always show a check to cloud IPs, so a runner mints its own anonymous session (`cloud/bbc_mint.py`, a patched Firefox installed only inside that job) by filling the search form like a person, then replays it. It never clicks or solves a check; if one appears it stops and the breaker cools down. A session captured on a PC (`bbc_session.cmd`) is kept as a fallback.

## Where things are

| Path | What it is |
|---|---|
| `app/index.html` | The whole page (Search, Watching, Map, Settings), plus `app/pwa/` for push |
| `web/functions/api/` | Pages Functions: search jobs, watches, alerts, push, health, secrets |
| `web/schema.sql` | D1 tables |
| `cloud/` | Seller adapters and the runner scripts (`hosted.py`, `scout.py`, `fscout.py`, `bbc_mint.py`) |
| `.github/workflows/` | `trip.yml`, `watch.yml`, `scout.yml`, `flights_scout.yml` and probes |
| `scripts/` | Builds the route data behind the map |
| `docs/` | Architecture diagram and its source |

## Run and deploy

```bash
start.cmd                  # local page on http://localhost:8790 (only the sellers that work from a PC)
bash web/deploy.sh         # publish the page and the API to Cloudflare Pages
node web/test/dedup.test.mjs && node web/test/deals.test.mjs && node web/test/push.test.mjs && node web/test/health.test.mjs
```

The hosted page needs an access key (kept out of the repo) and three secrets: `RUNNER_SECRET` (also a GitHub secret), a fine-grained `GH_TOKEN` that can dispatch workflows on this repo only, and the VAPID keys for push.

## Status and limits

- Verified end to end: a hosted search across all sellers (about 5 to 9 minutes), saved trips with history, deal alerts, the breaker, and BlaBlaCar from the cloud with no PC step.
- Not verified: how long a runner-minted BlaBlaCar session lives, and a push arriving on a real phone for every alert type.
- Trainline only works from a home IP, so it is not in the hosted page.
- Prices are for one adult. A return is two one-way searches, except in the deal alerts, which judge round trips.

`HANDOFF.md` has the secrets inventory, the full list of what is verified, and what to read before changing the runners.
