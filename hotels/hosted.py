"""Hosted lodging run: the GitHub runner side of the /hotels page. The city and dates come from the Worker (never from workflow inputs or logs: the repo is public).
  python hosted.py plan          resolve the city once and hand the answers to the seller jobs through the Worker
  python hosted.py run <src>     read one seller, save its answer
  python hosted.py finish        merge every saved answer into one list, upload it (gzip), tell the Worker it is done
Env: JOB, HOSTED_URL, RUNNER_SECRET. Prints nothing about the trip."""
import base64, gzip, json, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
JOB, URL, KEY = os.environ["JOB"], os.environ["HOSTED_URL"].rstrip("/"), os.environ["RUNNER_SECRET"]
CH = 300_000  # characters per saved chunk (a multiple of 4, so base64 chunks join cleanly)


def call(path, body=None, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(f"{URL}/api/{path}{'&' if '?' in path else '?'}job={JOB}", data=json.dumps(body).encode() if body is not None else None,
                                         headers={"x-runner": KEY, "content-type": "application/json", "user-agent": "travel-runner"}, method="POST" if body is not None else "GET")
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))


def put_chunks(kind, text):
    for i in range(0, max(len(text), 1), CH):
        call("hpush", {"op": "chunk", "kind": kind, "seq": i // CH, "data": text[i:i + CH]})


def seed_places(t):
    """the plan job saved its place lookups in the Worker: write them where place.py reads its cache, so no seller asks OpenStreetMap again"""
    import place
    if t.get("place"):
        os.makedirs(os.path.dirname(place._CACHE), exist_ok=True)
        open(place._CACHE, "w", encoding="utf-8").write(t["place"])


def plan():
    import place
    t = call("hplan")
    city = t["city"]
    try:
        place.resolve(city)
    except Exception:
        call("hpush", {"op": "final", "summary": None, "silent": False, "error": "We could not find that city. Check the spelling, or try the name in English."})
        sys.exit(1)
    for fn in (place.tripadvisor_geo, place.hostelworld_city_id):  # a failed lookup is not fatal: the seller that needs it reports its own error
        try:
            fn(city)
        except Exception:
            pass
    call("hpush", {"op": "place", "data": open(place._CACHE, encoding="utf-8").read() if os.path.exists(place._CACHE) else "{}"})
    call("hpush", {"op": "meta", "stage": "searching"})


def run(src):
    import search
    t = call("hplan")
    seed_places(t)
    call("hpush", {"op": "start", "src": src})
    t0 = time.time()
    try:
        r = search.run(src, t["city"], t["checkin"], t["checkout"])
    except Exception as e:
        r = {"source": src, "city": t["city"], "error": f"{type(e).__name__}: {str(e)[:150]}", "ms": 0}
    put_chunks("src:" + src, json.dumps(r, ensure_ascii=False))
    call("hpush", {"op": "srcdone", "src": src, "rows": len(r.get("rows") or []), "secs": round(time.time() - t0, 1), "error": r.get("error") if not r.get("rows") else None})


def summarize(pkg, ch):
    nights = pkg["meta"]["nights"] or 1
    mp, mr = float(ch.get("maxPrice") or 0), float(ch.get("minRating") or 0)
    V = [h for h in pkg["hotels"] if h["category"] in ch["types"] and (not mp or round(h["best"]["price_total"] / nights) <= mp) and (not mr or (h.get("rating") or 0) >= mr)]
    pool = [h for h in V if h.get("best_basis") != "bed"] or V
    return {"n": len(V), "cheapest": min((round(h["best"]["price_total"] / nights) for h in pool), default=None), "okIds": [s["source"] for s in pkg["meta"]["sources"] if s["ok"]],
            "lodgings": len(pkg["hotels"]), "generated_at": pkg["meta"]["generated_at"]}


def finish():
    import merge, search
    t = call("hplan")
    seed_places(t)
    call("hpush", {"op": "meta", "stage": "merging"})
    got = {s: call(f"hplan?src={s}") for s in search.CLOUD_SOURCES}
    results = [got.get(s) or {"source": s, "city": t["city"], "error": "no answer (the cloud job did not report)", "ms": 0} for s in search.CLOUD_SOURCES]
    if not any(r.get("rows") for r in results):
        call("hpush", {"op": "final", "summary": None})
        return
    pkg = merge.package(results, t["city"], t["checkin"], t["checkout"])
    for h in pkg["hotels"]:
        h.pop("members", None)  # the audit trail is not needed by the page
    raw = gzip.compress(json.dumps(pkg, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)
    put_chunks("final", base64.b64encode(raw).decode("ascii"))
    call("hpush", {"op": "final", "summary": summarize(pkg, t["choices"])})


if __name__ == "__main__":
    {"plan": plan, "run": lambda: run(sys.argv[2]), "finish": finish}[sys.argv[1]]()
