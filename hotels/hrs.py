"""HRS (hrs.com, German business-travel booking site): its results page POSTs svl-sales-hotelsearch.hrs.com/pec/v2/hotel-search/hotels (JSON, 123 hotels in Lyon in one answer, 1 MB),
read from the browser's own call (replaying it over plain HTTP gives 400). The cookie overlay covers the page, so the 'Accept essential only' button is clicked (never 'accept all').
City id from HRS's open suggestion API services.hrs-api.com/locations?query= (first category City). Price = whole stay for a double room (taxes in); ratings are HRS guest scores /10, stars are HRS's own."""
import json
from datetime import date
from browser import capture


def location(city):
    """City id from HRS's open location search. The result depends on the language
    (French 'Barcelone' in English returns a town in the Philippines), so both are
    asked and the city with the highest score wins."""
    from curl_cffi import requests as C
    best = None
    for lang in ("fr", "en"):
        r = C.get("https://services.hrs-api.com/locations", params={"query": city, "language": lang, "goog": 2}, impersonate="chrome", timeout=30).json()
        for x in r:
            if x.get("category") == "City" and x.get("group") == "LOCATION":
                if best is None or x.get("score", 0) > best.get("score", 0):
                    best = x
                break  # first city of each language is its best match
    if not best:
        raise RuntimeError(f"HRS: city '{city}' not found")
    return best["locationId"], best["name"], best.get("additionalName")


def parse(bodies, checkin, checkout, nights, link):
    rows, seen = [], set()
    for b in bodies:
        try:
            hotels = json.loads(b)["hotels"]
        except Exception:
            continue
        for h in hotels:
            hid = h.get("hotelId")
            offer = h.get("hotelOffer") or {}
            tp = (offer.get("totalPrice") or {}).get("amount")
            if hid in seen or not tp:
                continue
            seen.add(hid); d = h.get("hotelData") or {}
            ar = d.get("averageRating") or {}
            score = (ar.get("ratings") or {}).get("ALLHRS"); cnt = (ar.get("numberOfRatings") or {}).get("ALLHRS")
            geo = d.get("geoCoordinate") or {}
            img = (((d.get("thumbnailPicture") or {}).get("picture") or {}).get("cachedPicturePath")) or ""
            rows.append({"source": "HRS", "kind": "hotel", "name": d.get("hotelName"), "currency": (offer.get("totalPrice") or {}).get("currency", "EUR"), "nights": nights,
                         "price_total": round(tp, 2), "price_night": round(tp / nights, 2), "rating": round(score / 2, 2) if score else None,  # /10
                         "reviews": cnt, "stars": (d.get("hotelCategory") or {}).get("hrsStars") or None, "hotel_id": hid, "lat": geo.get("latitude"), "lng": geo.get("longitude"),
                         "checkin": checkin, "checkout": checkout, "link": link,
                         "image": img.replace("http://", "https://", 1) if img.startswith("http") else None})
    return rows


def search(city, checkin, checkout, adults=2):
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    loc, name, region = location(city)
    a, b = date.fromisoformat(checkin), date.fromisoformat(checkout)
    room = "DOUBLEROOM" if adults >= 2 else "SINGLEROOM"
    url = (f"https://www.hrs.com/en/list?location=%25{loc}&orderBy=Recommendations&startDateDay={a.day}&startDateMonth={a.month}&startDateYear={a.year}"
           f"&endDateDay={b.day}&endDateMonth={b.month}&endDateYear={b.year}&currency=EUR&rooms=1&numberOfAdults[0]={adults}&type[0]={room}&adults={adults}&children=0")
    _, hits = capture(url, match=("hotel-search/hotels",), wait=40, essential_cookies=r"Accept essential only",
                      until=lambda h: any(len(b) > 800000 for _, _, b in h))
    rows = parse([bd for _, _, bd in hits], checkin, checkout, nights, url)
    if not rows:
        raise RuntimeError("HRS: the hotel-search call returned no priced hotel (blocked or layout changed?)")
    return rows
