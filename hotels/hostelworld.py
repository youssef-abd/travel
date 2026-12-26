"""Hostelworld (hostels + cheap private rooms): plain HTTP to its own open mobile API (api.m.hostelworld.com/2.2, no key, no login).
The website page ignores dates (generic 'from' prices), the API returns only properties that have beds for the dates, with date-specific prices.
City ids: add a city by reading `city.id` of any of its properties (GET /2.2/properties/<id>/)."""
from datetime import date

CITY_IDS = {"lyon": 1180}
API = "https://api.m.hostelworld.com/2.2"


def search(city, checkin, checkout, adults=1):
    from curl_cffi import requests as C
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    cid = CITY_IDS.get(city.strip().lower())
    if not cid:
        raise RuntimeError(f"Hostelworld: unknown city '{city}' (add its id to CITY_IDS)")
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
                         "reviews": int(rate["numberOfRatings"]) if rate.get("numberOfRatings") else None, "stars": None,
                         "free_cancel": bool(p.get("freeCancellationAvailable")), "checkin": checkin, "checkout": checkout,
                         "link": f"https://www.hostelworld.com/hostels/p/{p['id']}/?from={checkin}&to={checkout}&guests={adults}"})
        if not (d.get("pagination") or {}).get("next"):
            break
        page += 1
    if not rows:
        raise RuntimeError("Hostelworld: no property with beds for those dates")
    return rows
