"""Cheap-trip scout: runs in GitHub Actions every few hours. Asks the Worker which alerts exist, scans Flixbus day by day for each
(a fixed route, or a rotating batch of destinations for "explore" alerts) and posts the cheapest ride of every day back; the Worker pairs
outbound + return, decides what is cheap and sends the push. Prints nothing: workflow logs are public and the alerts are private.
Dry run on the PC (no Worker, no secrets): python scout.py --dry Lyon Barcelona 2 4 14"""
import datetime, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from curl_cffi import requests as C

API = "https://global.api.flixbus.com/search"
BATCH = 12          # destinations per explore run (the rest come on the next runs)
THREADS = 8
PAUSE = 0.15        # seconds between a worker thread's requests: it is a public API, be gentle
WEEK = 7 * 86400
# cities Flixbus plausibly serves from the south-east of France, tried by name; one that has no route simply returns nothing and is retried weekly
CANDIDATES = """Paris|Marseille|Nice|Toulouse|Bordeaux|Montpellier|Grenoble|Annecy|Avignon|Nimes|Clermont-Ferrand|Dijon|Strasbourg|Lille|Nantes|Rennes|Perpignan
Geneve|Lausanne|Zurich|Bale|Berne|Milan|Turin|Genes|Florence|Rome|Venise|Barcelone|Madrid|Valence Espagne|Lisbonne|Bruxelles|Amsterdam|Londres
Cologne|Francfort|Munich|Berlin|Stuttgart|Luxembourg|Prague|Vienne|Andorre|Monaco|Lugano|Nuremberg""".replace("\n", "|").split("|")
_CITY = {}


def get(path, **params):
    for k in range(4):
        try:
            r = C.get(API + path, params=params, impersonate="chrome", timeout=30)
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(2 + 3 * k); continue
            r.raise_for_status()
            return r.json()
        except Exception:
            if k == 3: raise
            time.sleep(1 + 2 * k)


def city(name):
    if name not in _CITY:
        j = get("/autocomplete/cities", q=name, lang="fr", flixbus_cities_only="false")
        _CITY[name] = (j[0]["id"], j[0]["name"]) if j else None
    return _CITY[name]


def day_fare(oid, did, day):
    """cheapest bookable ride between two Flixbus cities on one day, or None"""
    time.sleep(PAUSE)
    d = datetime.date.fromisoformat(day)
    j = get("/service/v4/search", from_city_id=oid, to_city_id=did, departure_date=d.strftime("%d.%m.%Y"), products='{"adult":1}', currency="EUR", locale="fr",
            search_by="cities", include_after_midnight_rides=1)
    best = None
    for trip in j.get("trips", []):
        for v in trip.get("results", {}).values():
            if v.get("status") != "available": continue
            p = v["price"]["total"]
            if best is None or p < best["price"]:
                du = v["duration"]
                best = {"day": day, "price": p, "minutes": du["hours"] * 60 + du["minutes"], "dep": v["departure"]["date"], "arr": v["arrival"]["date"], "changes": max(len(v.get("legs", [])) - 1, 0)}
    if best:
        best["link"] = f"https://shop.global.flixbus.com/search?departureCity={oid}&arrivalCity={did}&rideDate={d.strftime('%d.%m.%Y')}&adult=1&_locale=fr"
    return best


def scan(origin, dest, nmin, nmax, horizon, pool):
    o, d = city(origin), city(dest)
    if not o or not d or o[0] == d[0]:
        return None
    t0 = datetime.date.today() + datetime.timedelta(days=1)
    out_days = [(t0 + datetime.timedelta(days=i)).isoformat() for i in range(horizon)]
    ret_days = [(t0 + datetime.timedelta(days=nmin + i)).isoformat() for i in range(horizon + nmax - nmin)]
    jobs = [pool.submit(day_fare, o[0], d[0], x) for x in out_days] + [pool.submit(day_fare, d[0], o[0], x) for x in ret_days]
    res, bad = [], 0
    for j in jobs:
        try: res.append(j.result())
        except Exception: res.append(None); bad += 1
    if bad > len(jobs) // 3:  # Flixbus was refusing us: do not report a half-empty scan as "no trips"
        raise RuntimeError("Flixbus refused too many requests")
    n = len(out_days)
    return [r for r in res[:n] if r], [r for r in res[n:] if r]


def pick_dests(a, scanned):
    if a["kind"] == "route":
        return [a["dest"]]
    now = time.time(); seen = scanned.get(a["id"], {})
    todo = [c for c in CANDIDATES if c.lower() != a["origin"].lower() and not (c in seen and seen[c]["n"] == 0 and now - seen[c]["t"] < WEEK)]
    todo.sort(key=lambda c: seen.get(c, {"t": 0})["t"])
    return todo[:BATCH]


def main():
    if "--dry" in sys.argv:
        origin, dest, nmin, nmax, horizon = sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
        with ThreadPoolExecutor(THREADS) as pool:
            r = scan(origin, dest, nmin, nmax, horizon, pool)
        if r is None: print("scan failed or unknown city"); return
        out, ret = r
        print(len(out), "outbound days with a ride,", len(ret), "return days")
        json.dump({"out": out, "ret": ret}, open(os.path.join(os.environ.get("TMPDIR", os.getcwd()), "scout_dry.json"), "w"))
        return
    url, key = os.environ["HOSTED_URL"].rstrip("/"), os.environ["RUNNER_SECRET"]
    h = {"x-runner": key}
    import health
    g = health.status().get("flixbus", {"mode": "ok"})
    if g["mode"] == "paused":
        return                      # circuit breaker open: do not touch Flixbus until its cooldown ends
    probe, ok_any, bad = g["mode"] == "probe", False, None
    plan = C.get(url + "/api/scout", headers=h, timeout=30).json()
    with ThreadPoolExecutor(THREADS) as pool:
        for a in plan["alerts"]:
            for dest in pick_dests(a, plan["scanned"]):
                try:
                    r = scan(a["origin"], dest, a["nmin"], a["nmax"], a["horizon"], pool)
                except Exception as e:
                    bad = str(e); r = None
                    if probe: break
                if r is None: continue
                C.post(url + "/api/scout", headers=h, json={"alert": a["id"], "dest": dest, "out": r[0], "ret": r[1]}, timeout=60)
                ok_any = True
                if probe: break     # half-open: one destination is enough to know
    if ok_any: health.report("flixbus", True)
    elif bad: health.report("flixbus", False, bad)


if __name__ == "__main__":
    main()
