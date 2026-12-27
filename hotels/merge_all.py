"""Merge step of the hotels workflow: python merge_all.py <results_dir> <city> <checkin> <checkout>  ->  hotels.json = {meta, hotels} (merge.package) + a readable summary.
A source whose job crashed leaves no file: it is reported as an error, the others still merge."""
import glob, json, os, sys
import merge, search
d, city, a, b = sys.argv[1:5]
got = {}
for f in glob.glob(os.path.join(d, "out_*.json")):
    r = json.load(open(f, encoding="utf-8")); got[r["source"]] = r
results = [got.get(s) or {"source": s, "city": city, "error": "no result file (the job crashed or was cancelled)", "ms": 0} for s in search.CLOUD_SOURCES]
results += [r for s, r in got.items() if s not in search.CLOUD_SOURCES]
pkg = merge.package(results, city, a, b)
json.dump(pkg, open("hotels.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
m = pkg["meta"]; c = m["counts"]
lines = [f"## Hotels: {m['place']['name']} ({m['place'].get('country')}), {a} to {b}, {m['nights']} nights", "",
         f"{c['rows']} rows -> **{c['lodgings']} lodgings** ({', '.join(f'{k} {v}' for k, v in c['by_category'].items())}), {c['multi_source']} found by 2+ sources", "",
         "| source | rows | secs | error |", "|---|---|---|---|"] + [f"| {x['source']} | {x['rows']} | {x['secs']} | {x['error'] or ''} |" for x in m["sources"]]
print("\n".join(lines))
if os.environ.get("GITHUB_STEP_SUMMARY"):
    open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8").write("\n".join(lines) + "\n")
