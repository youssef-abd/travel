"""python search.py <city> <checkin YYYY-MM-DD> <checkout YYYY-MM-DD> [out.json] [--browser] [--merge] : every source, one failing source never stops the others.
Plain-HTTP sources run in parallel (~15 s). Google Hotels is a browser source since 2026-12-27. With --browser the stealth-browser sources (Booking, Agoda, Trip.com, Kayak; local PC only) run one after the other (~40 s each).
Rows share: source, kind, name, price_total, price_night, nights, currency EUR, rating (0-5), reviews, stars, link."""
import importlib, json, sys, time
from concurrent.futures import ThreadPoolExecutor

SOURCES = ["xotelo", "hostelworld", "airbnb"]
# the sources that work from a cloud IP (measured 2026-12-27); the others are PC-only (kayak, hotelscom, abritel, google_hotels: Google answers its own HTTP 500 page to every runner load, 0 of 14) or opt-in (lastminute: slow, 4-17 min)
CLOUD_SOURCES = ["xotelo", "hostelworld", "airbnb", "booking", "agoda", "tripcom", "accor", "hrs", "trivago", "expedia", "lastminute"]
SELF_RETRY = {"lastminute", "tripcom"}  # these retry inside their own search(); the runner does not add a second round
BROWSER_SOURCES = ["google_hotels", "booking", "agoda", "tripcom", "kayak", "abritel", "accor", "hrs", "lastminute", "trivago", "hotelscom", "expedia"]


def run(src, city, a, b):
    """One source. A browser source that fails or comes back empty gets ONE more try after a pause (flaky pages, slow clicks); an IP block (HTTP 429/403) is never retried: that only hammers the site."""
    t = time.time(); tries = 0
    while True:
        tries += 1
        try:
            rows = importlib.import_module(src).search(city, a, b)
            if rows or src not in BROWSER_SOURCES or src in SELF_RETRY or tries >= 2:
                return {"source": src, "city": city, "rows": rows, "tries": tries, "ms": int((time.time() - t) * 1000)}
            err = "no rows"
        except Exception as e:
            err = f"{type(e).__name__}: {str(e)[:200]}"
            if src not in BROWSER_SOURCES or src in SELF_RETRY or tries >= 2 or "HTTP 429" in err or "HTTP 403" in err:
                return {"source": src, "city": city, "error": err, "tries": tries, "ms": int((time.time() - t) * 1000)}
        time.sleep(15)


def search(city, a, b, browser=False):
    with ThreadPoolExecutor(len(SOURCES)) as ex:
        res = list(ex.map(lambda s: run(s, city, a, b), SOURCES))
    if browser:
        res += [run(s, city, a, b) for s in BROWSER_SOURCES]  # one browser at a time
    return res


if __name__ == "__main__":
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    city, a, b = args[:3]
    res = search(city, a, b, browser="--browser" in sys.argv)
    for r in res:
        rows = r.get("rows", [])
        cheap = min(rows, key=lambda x: x["price_night"]) if rows else None
        print(f"{r['source']:14} {len(rows):4} rows {r['ms']:6} ms  " + (f"cheapest {cheap['price_night']} EUR/night: {cheap['name'][:40]}" if cheap else r["error"]))
    if len(args) > 3:
        json.dump(res, open(args[3], "w", encoding="utf-8"), ensure_ascii=False)
    if "--merge" in sys.argv:  # the same hotel from several sources in one row (see merge.py)
        import merge
        hotels = merge.merge(res, city=city)
        print(f"\nmerged: {sum(len(r.get('rows', [])) for r in res)} rows -> {len(hotels)} hotels, {sum(1 for h in hotels if h['n_sources'] > 1)} seen by 2+ sources")
        for h in [h for h in hotels if h["n_sources"] > 1][:8]:
            print(f"  {h['name'][:44]:44} {h['n_sources']} sources, best {h['best']['price_total']} EUR via {h['best']['source']} (spread {str(h['spread']) + 'x' if h['spread'] else '-'})")
        if len(args) > 3:
            json.dump(hotels, open(args[3].replace(".json", "") + ".merged.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
