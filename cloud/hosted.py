"""Hosted mode: the GitHub runner side of the Cloudflare page. Trip details come from the Worker (never from workflow inputs or logs, the repo is public).
  python hosted.py plan            scan the date ranges, pick the cheapest days, write the matrix
  python hosted.py run I          search the I-th seller task (details fetched from the Worker), push the rows
  python hosted.py finish          mark the job done
Env: JOB, HOSTED_URL, RUNNER_SECRET. Never print the trip."""
import concurrent.futures as F
import datetime, json, os, sys, urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import health
JOB, URL, KEY = os.environ["JOB"], os.environ["HOSTED_URL"].rstrip("/"), os.environ["RUNNER_SECRET"]
SELLERS = ["bahn", "omio", "sncf", "checkmybus", "ouigo", "raileurope", "edreams", "skyscanner", "kiwi", "tripcom", "bookingflights", "ryanair", "blablacar", "opodo", "govoyages", "trainpal", "tictactrip", "trenitalia"]  # slowest first: GitHub runs 20 jobs at a time and starts the matrix in this order
DEEP = 3


def call(path, body=None):
    req = urllib.request.Request(f"{URL}/api/{path}{'&' if '?' in path else '?'}job={JOB}", data=json.dumps(body).encode() if body is not None else None,
                                 headers={"x-runner": KEY, "content-type": "application/json", "user-agent": "travel-runner"}, method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def meta(**patch):
    call("push", {"op": "meta", "patch": patch})


def result(src, d, day, rows=None, error=None, shard=None):
    call("push", {"op": "result", "src": src, "dir": d, "day": day, "rows": rows, "error": error, "shard": shard})


def days(a, b):
    a, b = datetime.date.fromisoformat(a), datetime.date.fromisoformat(b)
    if b < a:
        a, b = b, a
    return [(a + datetime.timedelta(n)).isoformat() for n in range((b - a).days + 1)]


def pick(ds, lows):
    known = sorted([d for d in ds if d in lows], key=lambda d: lows[d])[:DEEP]
    rest = [d for d in ds if d not in known]
    return sorted(known + rest[: max(0, DEEP - len(known))])[:DEEP] if len(ds) > DEEP else list(ds)


def usd_eur():
    try:
        with urllib.request.urlopen("https://api.frankfurter.app/latest?from=USD&to=EUR", timeout=15) as r:
            return float(json.load(r)["rates"]["EUR"])
    except Exception:
        return 0.85


def norm(rows):
    fx = None
    for x in rows:
        if x.get("currency") == "USD":
            fx = fx or usd_eur()
            x["price"] = round(x["price"] * fx, 2); x["label"] += " (USD, converted)"
            if x.get("source") == "Rail Europe": x["link"] = "https://www.raileurope.com/fr"
        x.pop("currency", None)
    return rows


BAHN_SHARDS = 3


def plan():
    import flixbus
    p = call("plan")
    o, d = p["from"], p["to"]
    dirs = {"out": (o, d, days(p["out_a"], p["out_b"]))}
    if p.get("ret_a"):
        dirs["ret"] = (d, o, days(p["ret_a"], p.get("ret_b") or p["ret_a"]))
    meta(stage="scan", dirs={k: [v[0], v[1], v[2]] for k, v in dirs.items()})
    scan, fix = {k: {} for k in dirs}, {}
    multi = any(len(v[2]) > 1 for v in dirs.values())

    def fl(k, a, b, day):
        try:
            return k, day, flixbus.search(a, b, day)
        except Exception as e:
            return k, day, str(e)[:150]
    with F.ThreadPoolExecutor(8) as ex:
        for k, day, rows in ex.map(lambda t: fl(*t), [(k, a, b, day) for k, (a, b, ds) in dirs.items() for day in ds]):
            fix[(k, day)] = rows
            if isinstance(rows, list) and rows:
                scan[k][day] = min(r["price"] for r in rows)
    if multi:  # Rail Europe 7-day strip for trains, one window per 7 days; sequential (one browser at a time)
        try:
            import raileurope
            fx = usd_eur()
            for k, (a, b, ds) in dirs.items():
                for mid in (ds[3::7] or ds[:1]):
                    try:
                        for r in raileurope.search(a, b, mid)[0]:
                            if r.get("mode") == "strip":
                                dd = r["depart"][:10]; scan[k][dd] = min(scan[k].get(dd, 1e9), round(r["price"] * fx, 2))
                    except Exception as e:
                        print("rail scan failed:", type(e).__name__, flush=True)
        except Exception as e:
            print("rail scan unavailable:", type(e).__name__, flush=True)
    deep, tasks, matrix, paused, probed, n_task = {}, [], [], [], set(), 0
    H = health.status()  # circuit breakers: a paused seller gets no runner; a recovering one gets ONE test task first
    for k, (a, b, ds) in dirs.items():
        deep[k] = pick(ds, scan[k]) if len(ds) > 1 else list(ds)
        for day in deep[k]:
            tasks.append({"src": "flixbus", "dir": k, "day": day})
            for s in SELLERS:
                for sh in (range(BAHN_SHARDS) if s == "bahn" else [None]):  # DB is the slowest seller: its trips are shared by several machines
                    t = {"src": s, "dir": k, "day": day, **({"shard": sh, "shards": BAHN_SHARDS} if sh is not None else {})}
                    tasks.append(t); idx, n_task = n_task, n_task + 1  # matrix "i" = position among the non-flixbus tasks (run() indexes the same list)
                    g = H.get(s, {"mode": "ok"})
                    if g["mode"] == "paused" or (g["mode"] == "probe" and s in probed):
                        paused.append((t, g))
                    else:
                        if g["mode"] == "probe": probed.add(s)
                        matrix.append({"i": idx, "src": s})
    meta(scan=scan, deep=deep, tasks=tasks, stage="search")
    for t, g in paused:  # tell the page why a seller is missing, without starting a machine for it
        why = (f"Needs you: {g.get('reason') or 'action needed'}" if g.get("kind") == "needs_you"
               else f"Paused after repeated {'blocks' if g.get('kind') == 'blocked' else 'errors'}, next try {health.when(g.get('until'))}" if g["mode"] == "paused"
               else "Re-testing this seller with one search first")
        result(t["src"], t["dir"], t["day"], error=why, shard=t.get("shard"))
    for k, (a, b, ds) in dirs.items():  # Flixbus rows are already in hand for every day
        for day in deep[k]:
            rows = fix.get((k, day))
            if isinstance(rows, list):
                result("flixbus", k, day, rows=rows)
            else:
                result("flixbus", k, day, error=rows or "no answer")
    with open(os.environ["GITHUB_OUTPUT"], "a") as g:
        g.write("matrix=" + json.dumps({"include": matrix}) + "\n")


def run(i):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    m = call("plan?full=1")  # the trip details come from the Worker, so they never sit in the workflow's env or logs
    t = [x for x in m["tasks"] if x["src"] != "flixbus"][int(i)]
    src, k, day = t["src"], t["dir"], t["day"]
    o, d = m["dirs"][k][0], m["dirs"][k][1]
    try:
        call("push", {"op": "start", "src": src, "dir": k, "day": day, "shard": t.get("shard")})  # lets the page animate only what is really running
    except Exception:
        pass
    import importlib, threading
    from engine import SOURCES

    def _too_long():  # a hung seller must not keep the whole search "running" for hours (a Skyscanner job hung >1 h on 2026-12-30): report it and stop this job
        try:
            result(src, k, day, error="TimeoutError: took longer than 11 minutes, stopped", shard=t.get("shard"))
            health.report(src, False, "TimeoutError: took longer than 11 minutes")
        finally:
            os._exit(1)
    dog = threading.Timer(660, _too_long); dog.daemon = True; dog.start()
    try:
        mod, kw = SOURCES[src]
        extra = {"shard": t["shard"], "shards": t["shards"]} if "shard" in t else {}
        rows, _ = importlib.import_module(mod).search(o, d, day, **kw, **extra)
        dog.cancel()
        result(src, k, day, rows=norm([r for r in rows if r.get("mode") != "strip"]), shard=t.get("shard"))
        health.report(src, True)
    except Exception as e:
        dog.cancel()
        result(src, k, day, error=f"{type(e).__name__}: {str(e)[:150]}", shard=t.get("shard"))
        health.report(src, False, f"{type(e).__name__}: {e}")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "plan":
        try:
            plan()
        except Exception as e:
            meta(stage="done", error=f"Plan failed: {type(e).__name__}: {str(e)[:150]}"); raise
    elif cmd == "run":
        run(sys.argv[2])
    elif cmd == "finish":
        meta(stage="done")
