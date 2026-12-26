"""Airbnb: plain HTTP through the open-source `pyairbnb` library (pip install pyairbnb; it keeps up with Airbnb's rotating API key and query hash).
Search is by map box, not by city name: add a city's box to BOXES. One call = up to ~220 listings in ~7 s (Airbnb stops paging at ~270 per box)."""
import warnings
from datetime import date

BOXES = {"lyon": dict(ne_lat=45.80, ne_long=4.90, sw_lat=45.70, sw_long=4.78, zoom_value=12)}


def search(city, checkin, checkout, adults=2, complete=False):
    import pyairbnb
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    box = BOXES.get(city.strip().lower())
    if not box:
        raise RuntimeError(f"Airbnb: unknown city '{city}' (add its map box to BOXES)")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # 'results may be incomplete' is expected without complete=True
        res = pyairbnb.search_all(check_in=checkin, check_out=checkout, price_min=0, price_max=0, currency="EUR", language="fr", proxy_url="",
                                  timeout=40, complete=complete, **box)
    rows = []
    for x in res:
        u = (x.get("price") or {}).get("unit") or {}
        amount = u.get("amount")
        if not amount:
            continue  # no price = not bookable for these dates
        digits = "".join(c for c in (u.get("curency_symbol") or "") if c.isdigit())
        if digits:  # pyairbnb splits '1 208 €' into amount 1.0 + symbol ' 208 €': glue the thousands back
            amount = float(f"{int(amount)}{digits}")
        per_night = "total" not in (u.get("qualifier") or "")
        total = round(amount * nights, 2) if per_night else float(amount)
        rate = x.get("rating") or {}
        title = x.get("title") or ""
        rows.append({"source": "Airbnb", "kind": "room" if title.lower().startswith(("chambre", "room")) else "apartment", "name": x.get("name") or title,
                     "title": title, "currency": "EUR", "nights": nights, "price_total": total, "price_night": round(total / nights, 2),
                     "rating": rate.get("value"), "reviews": int(rate["reviewCount"]) if str(rate.get("reviewCount", "")).isdigit() else None, "stars": None,
                     "badges": x.get("badges") or [], "checkin": checkin, "checkout": checkout,
                     "lat": (x.get("coordinates") or {}).get("latitude"), "lng": (x.get("coordinates") or {}).get("longitud"),
                     "link": f"https://www.airbnb.fr/rooms/{x['room_id']}?check_in={checkin}&check_out={checkout}&adults={adults}"})
    if not rows:
        raise RuntimeError("Airbnb: no priced listing returned")
    return rows
