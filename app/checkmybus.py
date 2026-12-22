"""CheckMyBus: bus comparison (Flixbus, BlaBlaCar Bus, Alsa, Busbud ...). Place lookup is an open API; the search itself needs a Google reCAPTCHA token, so a real Chrome page runs it
and we read the JSON the page receives (POST /api/search then /api/open long polling)."""
import datetime, json, re, time
from curl_cffi import requests as C

BASE = "https://www.checkmybus.fr"
MEDIUM = {0: "bus", 1: "train", 5: "plane"}  # CheckMyBus transportMedium: seen 0 = bus stop, 1 = train station, 5 = airport; anything else stays "other"
EPOCH_TICKS = 621355968000000000  # .NET ticks at 1970-01-01


def _place(q):
    r = C.get(f"https://autocomplete.checkmybus.com/api/complete/fr-fr/{q}", params={"count": 5}, impersonate="chrome", timeout=25)
    r.raise_for_status()
    for x in r.json():
        if x.get("SearchEntityType") == 1:  # a city (type 2 = airport)
            u = C.get(f"{BASE}/api/geo/cityurl", params={"cityid": x["Id"], "culture": "fr-FR"}, impersonate="chrome", timeout=25).json()["urlName"]
            return u, x["Name"]
    raise LookupError(f"CheckMyBus: no city '{q}'")


def _iso(ticks):
    return datetime.datetime.fromtimestamp((ticks - EPOCH_TICKS) / 1e7, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def _rows(batches, link):
    seen, rows = set(), []
    for j in batches:
        for m in j.get("connectionResultModels", []):
            for it in m.get("connectionResultItems", []):
                if it["id"] in seen or not it.get("price"):
                    continue
                seen.add(it["id"])
                rows.append({"source": "CheckMyBus", "mode": MEDIUM.get(it.get("transportMedium"), "other"), "from": it.get("neutralOriginStationName") or it.get("originStationName") or "",
                             "to": it.get("neutralDestinationStationName") or it.get("destinationStationName") or "",
                             "depart": it["departureDateTime"], "arrive": _iso(it["arrivalTicks"]),
                             "minutes": int(it["durationTicks"] / 6e8), "price": it["price"]["value"], "changes": it.get("stopover", 0),
                             "label": it.get("companyName") or "", "route": f"{it.get('originStationName', '')} → {it.get('destinationStationName', '')}", "link": link})
    return rows


def search(origin, dest, date):
    from chrome import session, accept_cookies
    (so, _), (sd, _) = _place(origin), _place(dest)
    link = f"{BASE}/{so}/{sd}?mode=search#departureDate={date}"
    pw, b, ctx = session()
    try:
        page = ctx.new_page()
        batches = []

        def on(r):
            try:
                if r.request.method == "POST" and re.search(r"/api/(open|search)(\?|$)", r.url) and r.status == 200:
                    j = json.loads(r.text())
                    if isinstance(j, dict) and "connectionResultModels" in j:
                        batches.append(j)
            except Exception:
                pass

        page.on("response", on)
        page.goto(link, wait_until="load")
        page.wait_for_timeout(3000)
        accept_cookies(page)
        last, still, t0 = -1, 0, time.time()
        while time.time() - t0 < 60:  # results arrive in waves; stop when nothing new for 8 s after the first ones
            page.wait_for_timeout(1000)
            n = sum(len(m.get("connectionResultItems", [])) for j in batches for m in j.get("connectionResultModels", []))
            still = still + 1 if n == last else 0
            last = n
            if n and still >= 8:
                break
        rows = _rows(batches, link)
        page.close()
        if not rows:
            raise RuntimeError("CheckMyBus returned no result (no connection that day, or the page was slow)")
        return rows
    finally:
        b.close(); pw.stop()
