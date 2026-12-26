"""python search.py <city> <checkin YYYY-MM-DD> <checkout YYYY-MM-DD> [out.json] : every source in parallel, one failing source never stops the others.
Rows share: source, kind (hotel|hostel|room|apartment), name, price_total, price_night, nights, currency EUR, rating (0-5), reviews, stars, link."""
import importlib, json, sys, time
from concurrent.futures import ThreadPoolExecutor

SOURCES = ["google_hotels", "hostelworld", "airbnb"]


def run(src, city, a, b):
    t = time.time()
    try:
        return {"source": src, "rows": importlib.import_module(src).search(city, a, b), "ms": int((time.time() - t) * 1000)}
    except Exception as e:
        return {"source": src, "error": f"{type(e).__name__}: {str(e)[:200]}", "ms": int((time.time() - t) * 1000)}


def search(city, a, b):
    with ThreadPoolExecutor(len(SOURCES)) as ex:
        return list(ex.map(lambda s: run(s, city, a, b), SOURCES))


if __name__ == "__main__":
    city, a, b = sys.argv[1:4]
    res = search(city, a, b)
    for r in res:
        rows = r.get("rows", [])
        cheap = min(rows, key=lambda x: x["price_night"]) if rows else None
        print(f"{r['source']:14} {len(rows):4} rows {r['ms']:6} ms  " + (f"cheapest {cheap['price_night']} EUR/night: {cheap['name'][:40]}" if cheap else r["error"]))
    if len(sys.argv) > 4:
        json.dump(res, open(sys.argv[4], "w", encoding="utf-8"), ensure_ascii=False)
