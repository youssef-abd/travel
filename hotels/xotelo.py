"""Xotelo (xotelo.com, free unofficial API on top of Tripadvisor's price-comparison box): no key, no browser.
GET data.xotelo.com/api/list?location_key=<Tripadvisor geo id>  -> the city's hotels (Lyon 360), sorted best_value
GET data.xotelo.com/api/rates?hotel_key=&chk_in=&chk_out=&currency=EUR&adults=&rooms=1 -> one price PER NIGHT (checked: flat when the stay gets longer) per seller
(Booking.com, Expedia, Hotels.com, Agoda, Trip.com, Skyscanner, the hotel's official site...). One rates call per hotel (~3 s), so only the `limit` best hotels are priced.
`/api/search` is RapidAPI-only, so the city id comes from CITY_KEYS (verified ids) or, for any other city, from Wikidata (place.tripadvisor_geo)."""
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date

BASE = "https://data.xotelo.com/api"
CITY_KEYS = {"lyon": "g187265", "paris": "g187147", "barcelone": "g187497", "barcelona": "g187497", "londres": "g186338", "london": "g186338",
             "geneve": "g188057", "genève": "g188057", "geneva": "g188057", "zurich": "g188113", "rome": "g187791", "milan": "g187849",
             "amsterdam": "g188590", "berlin": "g187323", "madrid": "g187514", "lisbonne": "g189158", "lisbon": "g189158", "marseille": "g187253",
             "nice": "g187234", "bruxelles": "g188644", "brussels": "g188644", "vienne": "g190454", "vienna": "g190454", "prague": "g274707", "bordeaux": "g187079"}


def _get(C, url, tries=2):
    last = None
    for _ in range(tries):
        try:
            r = C.get(url, impersonate="chrome", timeout=40)
            d = r.json()
            if r.status_code == 200 and not d.get("error"):
                return d["result"]
            last = f"HTTP {r.status_code} {str(d.get('error'))[:100]}"
        except Exception as e:
            last = f"{type(e).__name__}: {str(e)[:100]}"
    raise RuntimeError(last)


def search(city, checkin, checkout, adults=2, limit=30):
    from curl_cffi import requests as C
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    import place
    key = CITY_KEYS.get(city.strip().lower()) or place.tripadvisor_geo(city)
    if not key:
        raise RuntimeError(f"Xotelo: no Tripadvisor geo id found for '{city}' (Wikidata has none; add it to CITY_KEYS)")
    hotels = _get(C, f"{BASE}/list?location_key={key}&limit={limit}&offset=0&sort=best_value")["list"]

    def one(h):
        try:
            res = _get(C, f"{BASE}/rates?hotel_key={h['key']}&chk_in={checkin}&chk_out={checkout}&currency=EUR&adults={adults}&rooms=1")
        except RuntimeError:
            return None
        sellers = {x["name"]: float(x["rate"]) for x in res.get("rates") or [] if x.get("rate")}
        if not sellers:
            return None  # no seller has a room for these dates
        best = min(sellers, key=sellers.get)
        rs = h.get("review_summary") or {}
        geo = h.get("geo") or {}
        return {"source": "Xotelo", "kind": "hotel", "name": h["name"], "currency": "EUR", "nights": nights, "price_night": sellers[best],
                "price_total": round(sellers[best] * nights, 2), "best_seller": best, "sellers": dict(sorted(sellers.items(), key=lambda kv: kv[1])),
                "rating": rs.get("rating"), "reviews": rs.get("count"), "stars": None, "checkin": checkin, "checkout": checkout,
                "lat": geo.get("latitude"), "lng": geo.get("longitude"), "link": h.get("url"),
                "image": (h.get("image") or "").replace("/photo-o/", "/photo-s/") or None}

    with ThreadPoolExecutor(4) as ex:
        rows = [r for r in ex.map(one, hotels) if r]
    if not rows:
        raise RuntimeError("Xotelo: no hotel had a price for those dates")
    return rows
