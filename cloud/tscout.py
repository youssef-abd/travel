"""Train scout for the cheap-trip alerts: runs in GitHub Actions right after scout.py (Flixbus). One call to Tictactrip's OPEN price calendar
(api.tictactrip.eu/priceCalendar/range) returns the cheapest TRAIN price of every day for a whole stretch of days, so a destination costs two
calls (there, back) instead of ~90. Posts the same day-fare shape as the bus scout to the Worker (stored under "<dest> (train)"), which pairs
outbound + return, judges and notifies. Prints nothing: workflow logs are public and the alerts are private.
Dry run on the PC (no Worker, no secrets): python tscout.py --dry Lyon Barcelone 2 4 45"""
import datetime, json, os, sys, time, unicodedata, urllib.parse as up
from curl_cffi import requests as C

API = "https://api.tictactrip.eu"
BATCH = 15          # destinations per explore run (rotating, oldest first; the rest come on the next runs)
PAUSE = 0.4         # seconds between calls: it is an open API, be gentle
WEEK = 7 * 86400
# the names Tictactrip's autocomplete gives back for each place (checked 2026-12-30): a name it does not know simply resolves to nothing and is skipped.
# A destination with no train from the origin (calendar has no train price at all) is recorded as "nothing" and retried weekly.
DESTS = """Paris|Marseille|Nice|Toulouse|Bordeaux|Montpellier|Grenoble|Annecy|Avignon|Nîmes|Clermont-Ferrand|Dijon|Strasbourg|Lille|Nantes|Rennes|Perpignan
Genève|Lausanne|Zürich|Bâle|Berne|Milan|Turin|Gênes|Florence|Rome|Venise|Barcelone|Madrid|Valencia|Lisbon|Bruxelles|Amsterdam|Londres
Köln|Francfort|Munich|Berlin|Stuttgart|Luxembourg|Prague|Vienne|Monaco|Lugano|Nuremberg""".replace("\n", "|").split("|")
_CITY = {}


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if c.isalnum() and not unicodedata.combining(c))


def same(a, b):
    a, b = norm(a), norm(b)
    return a == b or (abs(len(a) - len(b)) <= 1 and (a.startswith(b) or b.startswith(a)))     # Bern / Berne


def get(path, **params):
    last = None
    for k in range(3):
        try:
            r = C.get(API + path, params=params, impersonate="chrome", timeout=30)
        except Exception as e:
            last = f"{type(e).__name__}: {e}"; time.sleep(1 + 2 * k); continue
        if r.status_code in (403, 429) or r.status_code >= 500:
            last = f"Tictactrip prices answered HTTP {r.status_code}"
            if r.status_code in (403, 429): break         # a block is never retried in a hurry: the breaker handles it
            time.sleep(2 + 3 * k); continue
        if r.status_code >= 400:
            raise LookupError(f"HTTP {r.status_code} {r.text[:80]}")
        return r.json()
    raise RuntimeError(last or "Tictactrip prices unreachable")


def city(name, strict):
    """{id, name} of a place from Tictactrip's autocomplete, or None. strict = the answer must be the place we asked for (our own rotating list:
    'Bale' once gave a town in Croatia, 'Monaco' gave Munich); the user's own typed destination is taken as given."""
    key = (name, strict)
    if key not in _CITY:
        time.sleep(PAUSE)
        j = get("/cities/autocomplete/", q=name)
        cities = [x for x in j if x.get("iscity")]
        c = cities[0] if cities else None
        if strict:      # our own list: take the answer that IS the place (not the first town whose name merely starts like it)
            c = next((x for x in cities if same(x["local_name"].split(",")[0], name)), None)
        _CITY[key] = {"id": c["city_id"], "name": c["local_name"].split(",")[0]} if c else None
    return _CITY[key]


def local(utc, off):
    sign = -1 if off.startswith("-") else 1
    d = datetime.datetime.fromtimestamp(utc, datetime.timezone.utc).replace(tzinfo=None) + sign * datetime.timedelta(hours=int(off[1:3]), minutes=int(off[3:5]))
    return d.strftime("%Y-%m-%dT%H:%M")


def link(a, b, day):
    pax = json.dumps([json.dumps({"id": 0, "category": "ADULT", "age": 30, "discountCards": []}, separators=(",", ":"))], separators=(",", ":"))
    return (f"https://www.tictactrip.eu/results?origin={up.quote(a['name'])}&originId={a['id']}&destination={up.quote(b['name'])}&destinationId={b['id']}"
            f"&outboundDate={day}&passengers={up.quote(pax, safe='')}")


def day_fares(a, b, start, end):
    """cheapest train of every day from a to b between two dates: [{day, price, minutes, dep, arr, changes, link}]. Days without a train are left out.
    The calendar's trip is the cheapest ride of ANY kind; its time is only used when that ride is the train itself."""
    time.sleep(PAUSE)
    cal = get("/priceCalendar/range", originId=a["id"], destinationId=b["id"], start=start.isoformat(), end=end.isoformat())
    out = []
    for x in cal if isinstance(cal, list) else []:
        t = x.get("trip")
        cents = ((t or {}).get("cheapestByMode") or {}).get("train")
        if not t or not cents or cents <= 0:
            continue
        f = {"day": x["date"], "price": round(cents / 100, 2), "link": link(a, b, x["date"])}
        if t.get("transportType") == "train" and t.get("priceCents") == cents:
            f.update(minutes=t.get("durationMinutes"), changes=t.get("numberOfStops"),
                     dep=local(t["departureUnixUtc"], t["departureOffset"]), arr=local(t["arrivalUnixUtc"], t["arrivalOffset"]))
        out.append(f)
    return out


def scan(origin, dest, nmin, nmax, horizon, strict):
    """([outbound days], [return days]) of train fares, or None when a place is unknown to Tictactrip"""
    o, d = city(origin, False), city(dest, strict)
    if not o or not d or o["id"] == d["id"]:
        return None
    t0 = datetime.date.today() + datetime.timedelta(days=1)
    out = day_fares(o, d, t0, t0 + datetime.timedelta(days=horizon - 1))
    ret = day_fares(d, o, t0 + datetime.timedelta(days=nmin), t0 + datetime.timedelta(days=horizon + nmax - 1))
    return out, ret


def pick_dests(a, scanned):
    if a["kind"] == "route":
        return [a["dest"]]
    now = time.time(); seen = scanned.get(a["id"], {})
    key = lambda c: c + " (train)"
    todo = [c for c in DESTS if norm(c) != norm(a["origin"]) and not (key(c) in seen and seen[key(c)]["n"] == 0 and now - seen[key(c)]["t"] < WEEK)]
    todo.sort(key=lambda c: seen.get(key(c), {"t": 0})["t"])
    return todo[:BATCH]


def main():
    if "--dry" in sys.argv:
        origin, dest, nmin, nmax, horizon = sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
        r = scan(origin, dest, nmin, nmax, horizon, False)
        if r is None: print("unknown city"); return
        out, ret = r
        print(len(out), "outbound days with a train,", len(ret), "return days")
        for x in out[:5]: print(" ", x["day"], x["price"], x.get("minutes"), x.get("dep"))
        return
    url, key = os.environ["HOSTED_URL"].rstrip("/"), os.environ["RUNNER_SECRET"]
    h = {"x-runner": key}
    import health
    g = health.status().get("ttcal", {"mode": "ok"})
    if g["mode"] == "paused":
        return                      # circuit breaker open: do not touch Tictactrip until its cooldown ends
    probe, ok_any, bad = g["mode"] == "probe", False, None
    plan = C.get(url + "/api/scout", headers=h, timeout=30).json()
    for a in plan["alerts"]:
        for dest in pick_dests(a, plan["scanned"]):
            try:
                r = scan(a["origin"], dest, a["nmin"], a["nmax"], a["horizon"], a["kind"] == "explore")
            except LookupError:
                continue            # a place or route Tictactrip does not know: about the trip, not the source
            except Exception as e:
                bad = str(e); r = None
                if probe or "HTTP 403" in bad or "HTTP 429" in bad: break   # blocked: stop asking, do not report a half-empty scan as "no trains"
            if r is None: continue
            C.post(url + "/api/scout", headers=h, json={"alert": a["id"], "dest": dest, "train": True, "out": r[0], "ret": r[1]}, timeout=60)
            ok_any = True
            if probe: break         # half-open: one destination is enough to know
        if bad and ("HTTP 403" in bad or "HTTP 429" in bad): break
    if ok_any: health.report("ttcal", True)
    elif bad: health.report("ttcal", False, bad)


if __name__ == "__main__":
    main()
