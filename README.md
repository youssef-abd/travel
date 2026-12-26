# Travel

One page that searches trains, buses, flights and carpools from many sellers at once, merges the same trip into one row, and watches prices for you.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.svg">
  <img src="docs/architecture-light.svg" alt="Architecture: the page calls Pages Functions, which store jobs in D1 and dispatch GitHub Actions runners that read the sellers; scouts, an hourly watch and a PC session feed the same API; push notifications go back to the page." width="900">
</picture>

*Diagram made with [Archify](https://github.com/tt-a1i/archify) (Apache-2.0). Its source is [docs/architecture.archify.json](docs/architecture.archify.json); the two SVGs are exports of it.*

## How a search runs

1. The page calls `/api/start` with the route and dates. The API stores the job in D1 and starts the `trip.yml` workflow with **only the job id**.
2. The runner fetches the trip from `/api/plan`, runs one job per seller (`cloud/*.py`), and pushes rows back to `/api/push`.
3. The page polls `/api/job` and fills in results as each seller answers. The same trip from several sellers is merged on mode, stations, times and train number.
4. A saved trip is searched again every hour (`watch.yml`) and keeps a price history.
5. Deal alerts need no dates: `scout.yml` (Flixbus, every 3 h) and `flights_scout.yml` (eDreams round trips, 3 times a day) post the cheapest fares, and a fare well below the place's usual price becomes a Web Push notification.

## Design rules

- **Public repo, private trips.** Trip details, searches, price history and secrets live only in D1 or Pages secrets. Workflow inputs and logs carry a job id and nothing else.
- **A seller that breaks is paused, not hammered.** A per-seller circuit breaker backs off, tests one search before trusting the seller again, and sends a push saying what broke, what came back and what needs a person.
- **No captcha is ever solved automatically.** BlaBlaCar's check is passed by hand on a PC (`bbc_session.cmd`), and the anonymous session is replayed from the cloud.
- **Sellers that block cloud IPs are not forced.** Trainline only works from a home PC, and Omio is often paused by the breaker because Cloudflare blocks the runners. No proxies, no spoofing.

## Where things are

| Path | What it is |
|---|---|
| `app/index.html` | The whole page (search, Watching, Map, Settings) plus `app/pwa/` for push |
| `web/functions/api/` | Pages Functions: search jobs, watches, alerts, push, health |
| `web/schema.sql` | D1 tables |
| `cloud/` | Seller adapters and the runner scripts (`hosted.py`, `scout.py`, `fscout.py`) |
| `.github/workflows/` | `trip.yml`, `watch.yml`, `scout.yml`, `flights_scout.yml` and probes |
| `scripts/` | Builds the route data behind the map |
| `docs/` | Architecture diagram |

## Run and deploy

```bash
start.cmd                  # local page on http://localhost:8790 (sellers that work from a PC)
bash web/deploy.sh         # publish the page and the API to Cloudflare Pages
node web/test/dedup.test.mjs && node web/test/deals.test.mjs && node web/test/push.test.mjs
```

`HANDOFF.md` has the secrets inventory, what is verified and what is not. Read it before changing the runners.
