"""CheckMyBus from a cloud runner (test): the page runs its own reCAPTCHA search; we only read the JSON it receives (POST /api/search then /api/open).
Nothing is solved or bypassed: if the cloud IP scores badly and the site returns no results, the adapter says so."""
import datetime, json, re, time
from curl_cffi import requests as C
from base import consent, fetch

BASE = "https://www.checkmybus.fr"
MEDIUM = {0: "bus", 1: "train", 5: "plane"}  # CheckMyBus transportMedium: seen 0 = bus stop, 1 = train station, 5 = airport; anything else stays "other"
EPOCH_TICKS = 621355968000000000  # .NET ticks at 1970-01-01


def _place(q):
    r = C.get(f"https://autocomplete.checkmybus.com/api/complete/fr-fr/{q}", params={"count": 5}, impersonate="chrome", timeout=25)
    r.raise_for_status()
    for x in r.json():
        if x.get("SearchEntityType") == 1:  # a city (type 2 = airport)
            u = C.get(f"{BASE}/api/geo/cityurl", params={"cityid": x["Id"], "culture": "fr-FR"}, impersonate="chrome", timeout=25).json()["urlName"]
            return u
    raise LookupError(f"CheckMyBus: no city '{q}'")


def _iso(ticks):
    return datetime.datetime.fromtimestamp((ticks - EPOCH_TICKS) / 1e7, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M")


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
                             "depart": it["departureDateTime"][:16], "arrive": _iso(it["arrivalTicks"]),
                             "minutes": int(it["durationTicks"] / 6e8), "price": it["price"]["value"], "changes": it.get("stopover") or 0,
                             "label": it.get("companyName") or "", "link": link})
    return _trim(rows)


def _trim(rows):
    """~300 raw connections a day: drop silly ones, one row per (departure, arrival, company), cheapest 3 per departure time."""
    if not rows:
        return rows
    fastest = min(r["minutes"] for r in rows if r["minutes"] > 0) if any(r["minutes"] > 0 for r in rows) else 0
    keep = {}
    for r in rows:
        if r["changes"] > 2 or (fastest and r["minutes"] > fastest * 2.5):
            continue
        k = (r["depart"], r["arrive"], r["label"])
        if k not in keep or r["price"] < keep[k]["price"]:
            keep[k] = r
    per = {}
    for r in sorted(keep.values(), key=lambda r: r["price"]):
        per.setdefault(r["depart"], [])
        if len(per[r["depart"]]) < 3:
            per[r["depart"]].append(r)
    return sorted((r for v in per.values() for r in v), key=lambda r: (r["depart"], r["price"]))


def search(origin, dest, date):
    so, sd = _place(origin), _place(dest)
    link = f"{BASE}/{so}/{sd}?mode=search#departureDate={date}"
    batches, box = [], {"seen": []}

    def on(r):
        try:
            if r.request.method == "POST" and "/api/" in r.url:
                box["seen"].append(f"{r.status} {r.url.split('?')[0][-40:]}")
            if r.request.method == "POST" and re.search(r"/api/(open|search)(\?|$)", r.url) and r.status == 200:
                j = json.loads(r.text())
                if isinstance(j, dict) and "connectionResultModels" in j:
                    batches.append(j)
        except Exception:
            pass

    def act(page):
        page.on("response", on)
        page.goto(link, wait_until="load")  # again, now that the listener is attached
        time.sleep(3); consent(page, ("J'ai compris !", "Tout accepter", "Accepter"))
        last, still, t0 = -1, 0, time.time()
        while time.time() - t0 < 75:
            time.sleep(1)
            n = sum(len(m.get("connectionResultItems", [])) for j in batches for m in j.get("connectionResultModels", []))
            still = still + 1 if n == last else 0
            last = n
            if n and still >= 8:
                break
        box["text"] = page.inner_text("body")
        if not n:
            page.screenshot(path="res_checkmybus.png", timeout=8000)

    fetch(link, act)
    rows = _rows(batches, link)
    if not rows:  # its own reCAPTCHA scores the visit: an empty answer is sometimes a one-off. One more plain visit after a pause (nothing is solved or clicked)
        time.sleep(30)
        batches.clear(); box["seen"].clear()
        fetch(link, act)
        rows = _rows(batches, link)
    text = "URL " + link + "\nPOST calls seen: " + "; ".join(box["seen"][:12]) + "\n" + box.get("text", "")[:3000]
    if not rows:
        raise RuntimeError("CheckMyBus gave no results from this cloud IP. " + "; ".join(box["seen"][:6]))
    return rows, text
