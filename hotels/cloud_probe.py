"""Runs ONE hotel source (argv[1]) for a city/dates (argv[2..4]) and prints a one-line verdict + 2 sample rows. Used by .github/workflows/hotels.yml to learn which sources work from a cloud IP."""
import json, sys, time
import search
src, city, a, b = sys.argv[1:5]
t = time.time()
r = search.run(src, city, a, b)
rows = r.get("rows", [])
print(f"VERDICT {src} headful={bool(__import__('os').environ.get('HOTELS_HEADFUL'))} rows={len(rows)} secs={int(time.time()-t)} error={r.get('error')}")
for x in rows[:2]:
    print("  ", x["name"][:50], x["price_total"], x["price_night"], x.get("rating"))
json.dump({"verdict": {"source": src, "rows": len(rows), "error": r.get("error")}, "sample": rows[:2]}, open(f"res_{src}_{'headful' if __import__('os').environ.get('HOTELS_HEADFUL') else 'headless'}.json", "w", encoding="utf-8"), ensure_ascii=False)
