"""Airbnb: plain HTTP through the open-source `pyairbnb` library (pip install pyairbnb; it keeps up with Airbnb's rotating API key and query hash).
Search is by map box: the box comes from the city name (OpenStreetMap bounding box, place.py), capped around the centre for huge areas. One call = up to ~220 listings in ~7 s (Airbnb stops paging at ~270 per box)."""
import warnings
from datetime import date



def box_for(city, max_span=0.25):
    import place
    p = place.resolve(city)
    lat0, lon0 = (p["south"] + p["north"]) / 2, (p["west"] + p["east"]) / 2
    h, w = min(p["north"] - p["south"], max_span) / 2, min(p["east"] - p["west"], max_span) / 2
    return dict(ne_lat=lat0 + h, ne_long=lon0 + w, sw_lat=lat0 - h, sw_long=lon0 - w, zoom_value=12 if max(h, w) < 0.1 else 11)


def search(city, checkin, checkout, adults=2, complete=False):
    import pyairbnb
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    box = box_for(city)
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
        imgs = x.get("images") or []
        photo = (imgs[0].get("url") or "") if imgs else ""
        gallery = [(u + ("&" if "?" in u else "?") + "im_w=480") for u in ((i.get("url") or "") for i in imgs[:4]) if u]
        rows.append({"source": "Airbnb", "kind": "room" if title.lower().startswith(("chambre", "room")) else "apartment", "name": x.get("name") or title,
                     "title": title, "currency": "EUR", "nights": nights, "price_total": total, "price_night": round(total / nights, 2),
                     "rating": rate.get("value"), "reviews": int(rate["reviewCount"]) if str(rate.get("reviewCount", "")).isdigit() else None, "stars": None,
                     "badges": x.get("badges") or [], "image": (photo + ("&" if "?" in photo else "?") + "im_w=480") if photo else None, "images": gallery, "checkin": checkin, "checkout": checkout,
                     "lat": (x.get("coordinates") or {}).get("latitude"), "lng": (x.get("coordinates") or {}).get("longitud"),
                     "link": f"https://www.airbnb.fr/rooms/{x['room_id']}?check_in={checkin}&check_out={checkout}&adults={adults}"})
    if not rows:
        raise RuntimeError("Airbnb: no priced listing returned")
    return rows
