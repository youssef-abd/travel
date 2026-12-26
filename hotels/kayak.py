"""Kayak hotels (meta-search): results page opened from a direct link (/hotels/<name>-c<city id>/<in>/<out>/2adults); the page polls POST /i/api/search/dynamic/hotels/poll
(1.5 MB, ~100 hotels, 1,787 in Lyon). Each hotel lists every seller with its whole-stay price (taxes included): Booking.com, Agoda, Hotels.com, the hotel's own site...
City id from Kayak's open suggest call smartyv2 (plain HTTP). Kayak and Booking belong to the same group."""
import json, re, unicodedata
from datetime import date
from browser import capture


def city(city_name):
    from curl_cffi import requests as C
    d = C.post("https://www.kayak.fr/mvm/smartyv2/search", params={"f": "j", "s": 50, "where": city_name, "lc_cc": "FR", "lc": "fr", "sv": 5}, impersonate="chrome", timeout=30).json()
    for x in d:
        if x.get("loctype") == "city":
            return x["id"], x["displayname"]
    raise RuntimeError(f"Kayak: city '{city_name}' not found")


def slug(displayname):
    s = unicodedata.normalize("NFKD", displayname).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9,]+", "-", s).replace(",-", ",").strip("-")


def parse(bodies, checkin, checkout, nights):
    rows, seen = [], set()
    for b in bodies:
        try:
            res = json.loads(b)["results"]
        except Exception:
            continue
        for r in res:
            name = r.get("localizedHotelName")
            if not name or r["hid"] in seen or not r.get("providers"):
                continue
            sellers = {}
            for p in r["providers"]:
                t = (p.get("totalPrice") or {}).get("price")
                if t:
                    sellers[p["localizedProviderName"]] = min(float(t), sellers.get(p["localizedProviderName"], 1e12))
            if not sellers:
                continue
            seen.add(r["hid"])
            best = min(sellers, key=sellers.get); rt = r.get("rating") or {}
            rows.append({"source": "Kayak", "kind": (r.get("classification") or {}).get("code") or "hotel", "name": name, "currency": "EUR", "nights": nights,
                         "price_total": sellers[best], "price_night": round(sellers[best] / nights, 2), "best_seller": best, "sellers": dict(sorted(sellers.items(), key=lambda kv: kv[1])),
                         "rating": round(rt["score"] / 2, 2) if rt.get("score") else None,  # /10
                         "reviews": rt.get("reviewCount"), "stars": int(r["stars"]) if r.get("stars") else None, "taxes_included": True,
                         "lat": ((r.get("geolocation") or {}).get("point") or {}).get("lat"), "lng": ((r.get("geolocation") or {}).get("point") or {}).get("lon"),
                         "checkin": checkin, "checkout": checkout, "link": "https://www.kayak.fr" + r["detailsUrl"] if r.get("detailsUrl") else None})
    return rows


def search(city_name, checkin, checkout, adults=2):
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    cid, disp = city(city_name)
    url = f"https://www.kayak.fr/hotels/{slug(disp)}-c{cid}/{checkin}/{checkout}/{adults}adults"
    big = lambda h: any("hotels/poll" in u and len(b) > 500000 for u, _, b in h)
    _, hits = capture(url, match=("hotels/poll",), wait=45, until=big)
    rows = parse([b for _, _, b in hits if len(b) > 100000], checkin, checkout, nights)
    if not rows:
        raise RuntimeError("Kayak: the poll call returned no hotels (blocked or layout changed?)")
    return rows
