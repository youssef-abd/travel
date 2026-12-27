"""One source of the hotels workflow: python cloud_one.py <src> <city> <checkin> <checkout>  ->  out_<src>.json (the search.run result + seconds)."""
import json, sys, time
import search
src, city, a, b = sys.argv[1:5]
t = time.time()
r = search.run(src, city, a, b)
r["secs"] = int(time.time() - t)
json.dump(r, open(f"out_{src}.json", "w", encoding="utf-8"), ensure_ascii=False)
print(f"VERDICT {src} rows={len(r.get('rows', []))} secs={r['secs']} error={r.get('error')}")
