"""Trainline: station lookup is open; journey search needs a DataDome session captured once from real Chrome (valid ~1 year, tied to this home IP)."""
import datetime, json, os, re, time
from curl_cffi import requests as C

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state", "trainline.json")
BASE = "https://www.thetrainline.com"
SEARCH_HDR = {"accept": "application/json", "x-version": "4.34.27239"}


def _loc(term):
    r = C.get(f"{BASE}/api/locations-search/v2/search", params={"searchTerm": term, "locale": "fr-FR", "limit": 6}, headers=SEARCH_HDR, impersonate="chrome", timeout=25)
    r.raise_for_status()
    locs = r.json()["searchLocations"]
    for kind in ("city", "stationGroup", "station"):  # whole city first, so every station of it is searched
        for x in locs:
            if x.get("locationType") == kind:
                return x["code"].split(":")[-1], x["name"]
    raise LookupError(f"Trainline: no place '{term}'")


def _capture():
    """Open a results page in real Chrome and keep its journey-search request (headers, body template) and Trainline cookies."""
    from chrome import session, accept_cookies
    pw, b, ctx = session()
    try:
        page = ctx.new_page()
        got = []
        page.on("request", lambda r: got.append(r) if "api/journey-search" in r.url and r.method == "POST" else None)
        d = datetime.date.today() + datetime.timedelta(days=14)
        page.goto(f"{BASE}/book/results?journeySearchType=single&origin=urn%3Atrainline%3Ageneric%3Aloc%3A4718&destination=urn%3Atrainline%3Ageneric%3Aloc%3A4916"
                  f"&outwardDate={d}T08%3A00%3A00&outwardDateType=departAfter&selectedTab=train&lang=fr", wait_until="domcontentloaded")
        time.sleep(5); accept_cookies(page)
        for _ in range(30):
            if got:
                break
            time.sleep(1)
        if not got:
            raise RuntimeError("Trainline: no search request seen (a captcha may be showing in the Chrome window: solve it, then search again)")
        r = got[0]
        st = {"url": r.url, "body": r.post_data, "headers": {k: v for k, v in r.headers.items() if k.lower() not in ("cookie", "content-length", "host")},
              "cookies": {c["name"]: c["value"] for c in ctx.cookies() if "thetrainline" in c["domain"]}, "ts": time.time()}
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        json.dump(st, open(STATE, "w", encoding="utf-8"))
        page.close()
        return st
    finally:
        b.close(); pw.stop()


def _show_check():
    """Leave a Chrome tab on Trainline in front so the owner can pass the check by hand (nothing here tries to solve it)."""
    from chrome import session
    pw, b, ctx = session()
    try:
        p = ctx.new_page()
        p.goto(BASE + "/fr", wait_until="domcontentloaded")
        p.bring_to_front()
    finally:
        b.close(); pw.stop()


def _post(st, oid, did, date):
    body = json.loads(st["body"])
    t = body["transitDefinitions"][0]
    t["origin"], t["destination"] = f"urn:trainline:generic:loc:{oid}", f"urn:trainline:generic:loc:{did}"
    t["journeyDate"]["time"] = f"{date}T05:00:00"
    return C.post(st["url"], data=json.dumps(body), headers=st["headers"], cookies=st["cookies"], impersonate="chrome", timeout=45)


def _minutes(iso):
    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?", iso or "")
    return int(m.group(1) or 0) * 60 + int(m.group(2) or 0) if m else None


def search(origin, dest, date):
    (oid, _), (did, _) = _loc(origin), _loc(dest)
    st = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else _capture()
    r = _post(st, oid, did, date)
    if r.status_code in (400, 403):  # session expired or refused: refresh once
        st = _capture()
        r = _post(st, oid, did, date)
    if r.status_code == 403:
        _show_check()
        raise RuntimeError("Trainline wants a human check. A Chrome window is open on Trainline: solve the slider or puzzle there, then search again.")
    if r.status_code != 200:
        raise RuntimeError(f"Trainline answered {r.status_code}")
    data = r.json()["data"]
    js = data["journeySearch"]
    best = {}
    for a in js["alternatives"].values():
        jid = a["id"].split("|")[-1]
        p = a["price"]["amount"]
        if jid not in best or p < best[jid]:
            best[jid] = p
    carriers, modes = data.get("carriers", {}), data.get("transportModes", {})
    link = (f"{BASE}/book/results?journeySearchType=single&origin=urn%3Atrainline%3Ageneric%3Aloc%3A{oid}&destination=urn%3Atrainline%3Ageneric%3Aloc%3A{did}"
            f"&outwardDate={date}T08%3A00%3A00&outwardDateType=departAfter&selectedTab=train&lang=fr")
    rows = []
    for jid, j in js["journeys"].items():
        if jid not in best:
            continue
        legs = [js["legs"][l] for l in j["legs"]]
        names = []
        kinds = set()
        for l in legs:
            c = (carriers.get(l.get("carrier")) or {}).get("name")
            if c and c not in names:
                names.append(c)
            kinds.add(((modes.get(l.get("transportMode")) or {}).get("mode") or (modes.get(l.get("transportMode")) or {}).get("name") or "").lower())
        kinds.discard("")
        mode = "bus" if kinds and all("bus" in k or "coach" in k for k in kinds) else "train" if kinds and not any("bus" in k or "coach" in k for k in kinds) else "mixed"
        rows.append({"source": "Trainline", "mode": mode, "depart": j["departAt"], "arrive": j["arriveAt"], "minutes": _minutes(j.get("duration")),
                     "price": best[jid], "changes": max(len(legs) - 1, 0), "label": " + ".join(names[:3]) or "Trainline", "link": link})
    return rows
