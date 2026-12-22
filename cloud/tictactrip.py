"""Tictactrip (comparator: trains, buses, carpools). City ids from its open autocomplete API, then the results page /results?... opens straight
from a link; the page gets a session token from Cloudflare Turnstile (passes by itself, Scrapling's Cloudflare click is OFF here, nothing is ever
clicked) and calls POST /trips/search-async then GET /trips/search-async/<id> until complete. We read that last JSON."""
import datetime, json, time, urllib.parse as up
from base import fetch

AC = """async (q) => { const r = await fetch('https://api.tictactrip.eu/cities/autocomplete/?q=' + encodeURIComponent(q)); const j = await r.json();
  const c = j.find(x => x.iscity) || j[0]; return c ? {id: c.city_id, name: c.local_name.split(',')[0], unique: c.unique_name} : null }"""
MODE = {"train": "train", "bus": "bus", "carpooling": "carpool"}


def link(a, b, date):
    pax = json.dumps([json.dumps({"id": 0, "category": "ADULT", "age": 30, "discountCards": []}, separators=(",", ":"))], separators=(",", ":"))
    q = f"origin={up.quote(a['name'])}&originId={a['id']}&destination={up.quote(b['name'])}&destinationId={b['id']}&outboundDate={date}&passengers={up.quote(pax, safe='')}"
    return "https://www.tictactrip.eu/results?" + q


def local(utc, off):
    sign = -1 if off.startswith("-") else 1
    d = datetime.datetime.fromtimestamp(utc, datetime.timezone.utc).replace(tzinfo=None) + sign * datetime.timedelta(hours=int(off[1:3]), minutes=int(off[3:5]))
    return d.strftime("%Y-%m-%dT%H:%M")


def parse(res, lnk):
    rows, seen = [], set()
    for kind, mode in MODE.items():
        for t in (res.get("trips") or {}).get(kind, []):
            if not t.get("available") or not t.get("priceCents"):
                continue
            dep, arr = local(t["departureUTC"], t["originOffset"]), local(t["arrivalUTC"], t["destinationOffset"])
            label = " + ".join(dict.fromkeys(t.get("companies") or [])) or ("Carpool" if mode == "carpool" else "Tictactrip")
            if mode == "carpool" and not label.startswith("Carpool"):
                label = "Carpool " + label
            key = (mode, dep, arr, t["priceCents"], label)
            if key in seen:
                continue
            seen.add(key)
            rows.append({"source": "Tictactrip", "mode": mode, "depart": dep, "arrive": arr, "minutes": int(t["durationMinutes"]), "price": t["priceCents"] / 100,
                         "changes": max(0, len(t.get("segments") or [1]) - 1), "label": label, "link": lnk})
    return rows


def search(origin, dest, date):
    box = {}

    def on_resp(r):
        if "api.tictactrip.eu/trips/search-async/" in r.url and r.request.method == "GET":
            try:
                j = json.loads(r.text())
                if "trips" in j and (j.get("complete") or "res" not in box):
                    box["res"] = j
                if j.get("complete"):
                    box["done"] = True
            except Exception:
                pass

    def act(page):
        page.on("response", on_resp)
        time.sleep(8)
        a = page.evaluate(AC, origin); b = page.evaluate(AC, dest)
        if not a or not b:
            box["error"] = f"Tictactrip: no city for '{origin if not a else dest}'"; return
        box["link"] = lnk = link(a, b, date)
        page.goto(lnk, wait_until="domcontentloaded")
        for _ in range(70):  # up to ~70 s for the async search to complete
            time.sleep(1)
            if box.get("done"):
                break
        box["text"] = "A " + json.dumps(a, ensure_ascii=False) + " B " + json.dumps(b, ensure_ascii=False) + "\nURL " + page.url + "\n" + page.inner_text("body")
        try: page.screenshot(path="res_tictactrip.png", timeout=8000)
        except Exception: pass

    fetch("https://www.tictactrip.eu/", act, solve_cf=False)
    if "error" in box:
        raise LookupError(box["error"])
    if "res" not in box:
        raise RuntimeError("BLOCKED: Tictactrip returned no search result (session token refused?)")
    rows = parse(box["res"], box["link"])
    if not rows:
        raise LookupError(f"Tictactrip: no trips returned for {origin} → {dest} on {date}")
    return rows, box.get("text", "")
