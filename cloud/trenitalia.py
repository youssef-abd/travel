"""Trenitalia France (webshop.trenitalia.fr, Turnit booking engine). The results page opens from a link:
/purchase?productType=ticket&origin={"value":"urn:uic:stn:..","label":..,"type":"stop"}&destination=..&departureDate=YYYY-MM-DD&passengers=1
and the page POSTs api.ds.trenitalia.fr/webshop-engine/agent/fr/offers/search (5 journeys per page + a 'next' link); the 'Suivant' button loads the next
pages. We read those JSON answers. Station codes: cloud/trenitalia_ids.json (urn:uic:stn:, captured once from the home page's autocomplete)."""
import json, os, re, time, unicodedata, urllib.parse as up
from base import fetch


def fold(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower().strip()) if unicodedata.category(c) != "Mn")


def ids(name):
    d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "trenitalia_ids.json"), encoding="utf-8"))
    x = d.get(fold(name))
    if not x:
        raise LookupError(f"Trenitalia: no station code for '{name}' (it sells France-Italy lines; add it to cloud/trenitalia_ids.json)")
    return x


def link(a, b, date):
    st = lambda s: json.dumps({"value": s["code"], "label": s["name"], "type": "stop"}, separators=(",", ":"), ensure_ascii=False)
    return "https://webshop.trenitalia.fr/purchase?" + up.urlencode({"productType": "ticket", "origin": st(a), "destination": st(b), "departureDate": date, "passengers": "1"})


def mins(iso):
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?", iso or "")
    return (int(m.group(1) or 0) * 1440 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)) if m else 0


def parse(journeys, lnk):
    rows, seen = [], set()
    for j in journeys:
        p = (j.get("lowestPrice") or {}).get("amount")
        if not p or not j.get("isOutbound", True):
            continue
        dep, arr = j["departureTime"][:16], j["arrivalTime"][:16]  # local times with their own offset
        legs = [l for t in j.get("trips", [])[:1] for l in t.get("legs", [])]
        names = list(dict.fromkeys((l.get("carrier") or {}).get("name", "").replace(" France", "") for l in legs))
        label = " + ".join(n for n in names if n) or "Trenitalia"
        key = (dep, arr, float(p))
        if key in seen:
            continue
        seen.add(key)
        rows.append({"source": "Trenitalia", "mode": "train", "depart": dep, "arrive": arr, "minutes": mins(j.get("duration")), "price": float(p),
                     "changes": int(j.get("transfers") or 0), "label": label, "link": lnk})
    return rows


def search(origin, dest, date):
    a, b = ids(origin), ids(dest)
    lnk = link(a, b, date)
    box = {"pages": []}

    def on_resp(r):
        if "webshop-engine/agent/fr/offers" in r.url:
            try:
                j = json.loads(r.text())
                if "journeys" in j:
                    box["pages"].append(j)
            except Exception:
                pass

    def act(page):
        page.on("response", on_resp)
        time.sleep(6)
        page.goto(lnk, wait_until="domcontentloaded")
        for _ in range(30):
            time.sleep(1)
            if box["pages"]:
                break
        for _ in range(8):  # 'Suivant' loads the next 5 journeys until the button is gone or disabled
            n = len(box["pages"])
            try: page.get_by_text("Suivant", exact=True).first.click(timeout=3000)
            except Exception: break
            for _ in range(10):
                time.sleep(1)
                if len(box["pages"]) > n:
                    break
            if len(box["pages"]) == n:
                break
        box["text"] = "A " + json.dumps(a, ensure_ascii=False) + " B " + json.dumps(b, ensure_ascii=False) + "\nURL " + page.url + "\n" + page.inner_text("body")
        try: page.screenshot(path="res_trenitalia.png", timeout=8000)
        except Exception: pass

    fetch("https://webshop.trenitalia.fr/purchase", act)
    journeys = [j for p in box["pages"] for j in p["journeys"]]
    rows = parse(journeys, lnk)
    if not rows:
        raise LookupError(f"Trenitalia: no trains returned for {origin} → {dest} on {date} (it only sells France-Italy lines and a few French ones)")
    return rows, box.get("text", "")
