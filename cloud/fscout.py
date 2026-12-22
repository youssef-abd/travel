"""Flight scout (round-trip fares from eDreams), part of the cheap-trip alerts. Runs in GitHub Actions; prints nothing (public logs, private alerts).
  python fscout.py plan     pick destinations + date windows for every alert, store the plan in the Worker, write the matrix size to $GITHUB_OUTPUT
  python fscout.py run I    search task I (fetched from the Worker), post the fares back (the Worker pairs nothing: eDreams already returns round trips)
Windows: Fridays 2, 4 and 6 weeks ahead, back after 3 nights (clamped to the alert's nights range). A flight search takes ~1.5 min, so flights are sampled, not scanned day by day."""
import datetime, json, os, sys, time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
URL, KEY = os.environ["HOSTED_URL"].rstrip("/"), os.environ["RUNNER_SECRET"]
BATCH = 8           # destinations per explore alert per run
WEEK = 7 * 86400
# cities served from Lyon by low-cost or main airlines; one with no flight just returns nothing and is retried weekly
DESTS = "Barcelona|Madrid|Lisbon|Porto|Naples|Rome|Venice|Milan|Athens|Prague|Dublin|London|Marrakech|Palma|Malaga|Seville|Valencia|Budapest|Berlin|Amsterdam|Vienna|Copenhagen|Edinburgh|Krakow".split("|")


def call(path, body=None):
    req = urllib.request.Request(URL + path, data=json.dumps(body).encode() if body is not None else None, method="POST" if body is not None else "GET",
                                 headers={"x-runner": KEY, "content-type": "application/json", "user-agent": "travel-runner"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r)


def windows(nmin, nmax):
    d = datetime.date.today() + datetime.timedelta(days=14)
    d += datetime.timedelta(days=(4 - d.weekday()) % 7)  # next Friday on or after +14 days
    nights = max(nmin, min(3, nmax))
    return [((d + datetime.timedelta(days=14 * k)).isoformat(), (d + datetime.timedelta(days=14 * k + nights)).isoformat()) for k in range(3)]


def plan():
    from airports import code
    p = call("/api/scout")
    tasks = []
    for a in p["alerts"]:
        try: code(a["origin"])
        except Exception: continue
        if a["kind"] == "route":
            dests = [a["dest"]]
        else:
            seen = p["scanned"].get(a["id"], {}); now = time.time()
            todo = [c for c in DESTS if c.lower() != a["origin"].lower() and not (seen.get(c + " (flight)", {}).get("n") == 0 and now - seen[c + " (flight)"]["t"] < WEEK)]
            todo.sort(key=lambda c: seen.get(c + " (flight)", {"t": 0})["t"])
            dests = todo[:BATCH]
        for d in dests:
            for out_day, ret_day in windows(a["nmin"], a["nmax"]):
                tasks.append({"alert": a["id"], "origin": a["origin"], "dest": d, "out_day": out_day, "ret_day": ret_day})
    tasks = tasks[:60]
    import health
    g = health.status().get("edreams", {"mode": "ok"})  # circuit breaker: paused = no runners at all, recovering = one test search
    if g["mode"] == "paused": tasks = []
    elif g["mode"] == "probe": tasks = tasks[:1]
    call("/api/scout?op=plan", {"tasks": tasks})
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
        f.write(f"n={len(tasks)}\nmatrix={json.dumps({'i': list(range(len(tasks)))})}\n")


def run(i):
    from edreams import search_rt
    t = call(f"/api/scout?task={i}")
    import health
    try:
        fares = search_rt(t["origin"], t["dest"], t["out_day"], t["ret_day"])
    except LookupError:
        return                      # no airport code known for this city: about the trip, not the source
    except Exception as e:
        health.report("edreams", False, f"{type(e).__name__}: {e}")
        return                      # blocked or timed out: never recorded as "no flights"
    if fares: health.report("edreams", True)
    call("/api/scout", {"alert": t["alert"], "dest": t["dest"], "flight": True, "out_day": t["out_day"], "ret_day": t["ret_day"], "fares": fares})


if __name__ == "__main__":
    plan() if sys.argv[1] == "plan" else run(int(sys.argv[2]))
