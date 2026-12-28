"""Hostelworld (hostels + cheap private rooms): plain HTTP to its own open mobile API (api.m.hostelworld.com/2.2, no key, no login).
The website page ignores dates (generic 'from' prices), the API returns only properties that have beds for the dates, with date-specific prices.
The city id is looked up from the name (place.hostelworld_city_id), nothing is fixed to one city."""
from datetime import date

API = "https://api.m.hostelworld.com/2.2"


def images(p, n=4):
    """the first photos of the property, resized by the image host (about 35 KB instead of 700 KB)"""
    out = []
    for g in (p.get("imagesGallery") or p.get("images") or [])[:n]:
        if g and g.get("prefix"):
            out.append("https://" + g["prefix"] + (",w_480,h_320,c_fill" if "image/upload" in g["prefix"] else "") + (g.get("suffix") or ""))
    return out


def image(p):
    return (images(p, 1) or [None])[0]


def search(city, checkin, checkout, adults=1):
    from curl_cffi import requests as C
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    import place
    cid = place.hostelworld_city_id(city)
    if not cid:
        raise RuntimeError(f"Hostelworld: no city page for '{city}'")
    rows, page = [], 1
    while page <= 6:
        r = C.get(f"{API}/cities/{cid}/properties/?currency=EUR&date-start={checkin}&num-nights={nights}&guests={adults}&per-page=50&page={page}",
                  impersonate="chrome", headers={"accept-language": "en-US,en;q=0.9"}, timeout=40)
        if r.status_code != 200:
            raise RuntimeError(f"Hostelworld API answered HTTP {r.status_code}: {r.text[:120]}")
        d = r.json()
        for p in d.get("properties", []):
            money = lambda k: float(p[k]["value"]) if p.get(k) and p[k].get("value") else None
            dorm, priv, low = money("lowestDormPricePerNight"), money("lowestPrivatePricePerNight"), money("lowestPricePerNight")
            night = low or dorm or priv
            if not night:
                continue
            rate = (p.get("overallRating") or {})
            rows.append({"source": "Hostelworld", "kind": "hostel" if p.get("type") == "HOSTEL" else (p.get("type") or "hostel").lower(), "name": p["name"],
                         "currency": "EUR", "nights": nights, "price_night": night, "price_total": round(night * nights, 2),
                         "dorm_night": dorm, "private_night": priv,  # dorm = one bed, private = one room
                         "rating": round(rate["overall"] / 20, 2) if rate.get("overall") else None,  # 0-5 scale like the other sources
                         "reviews": int(rate["numberOfRatings"]) if rate.get("numberOfRatings") else None, "stars": int(p["starRating"]) if p.get("starRating") else None,
                         "lat": p.get("latitude"), "lng": p.get("longitude"),
                         "image": image(p), "images": images(p), "free_cancel": bool(p.get("freeCancellationAvailable")), "checkin": checkin, "checkout": checkout,
                         "link": f"https://www.hostelworld.com/hostels/p/{p['id']}/?from={checkin}&to={checkout}&guests={adults}"})
        if not (d.get("pagination") or {}).get("next"):
            break
        page += 1
    if not rows:
        raise RuntimeError("Hostelworld: no property with beds for those dates")
    return rows
