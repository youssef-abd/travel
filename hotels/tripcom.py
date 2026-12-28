"""Trip.com hotels (fr.trip.com): the list page loads ~10 hotels per scroll through POST /restapi/soa2/34951/fetchHotelList (+ fetchDynamicRefreshList for the first screen), read from the
browser's own calls. Price = whole stay for the room shown, taxes and fees included ('1 chambre x 2 nuits (frais et taxes inclus)'). City id from the open getHotelKeywords call
(plain HTTP, first keyword of type 'CT' = city)."""
import json, re
from datetime import date
from browser import capture

KW_URL = "https://fr.trip.com/restapi/soa2/34951/getHotelKeywords"
NUM = lambda s: float(re.sub(r"[^\d,.]", "", str(s).replace("\xa0", "").replace("\u202f", "")).replace(",", "."))


def _keywords(q):
    from curl_cffi import requests as C
    body = {"queryInfo": {"keyword": q, "actionType": "destination"}, "head": {"platform": "PC", "cver": "0", "bu": "IBU", "group": "trip", "locale": "fr-FR", "region": "FR",
            "timezone": "1", "currency": "EUR", "extension": [{"name": "cityId", "value": ""}, {"name": "checkIn", "value": ""}, {"name": "checkOut", "value": ""}]}}
    d = C.post(KW_URL, data=json.dumps(body), impersonate="chrome", headers={"content-type": "application/json"}, timeout=30).json()
    return d["data"]["mainKeywordList"]["keywords"]


def city_id(city):
    """The plain name often returns only hotels that carry the name (Offenburg gives five hotels and no city), and the city exists under its
    French spelling (Offenbourg) that shows up when the country is added; so ask with the country too, then take the first city entry."""
    asked = [city]
    try:
        from place import resolve
        country = (resolve(city).get("country") or "").strip()
        if country:
            asked.append(f"{city} {country}")
    except Exception:
        pass
    for q in asked:
        for k in _keywords(q):
            ki = k["keyword"]["keywordContentInfo"]
            if ki.get("tripType") == "CT":
                return int(ki["keywordId"]), ki["keyword"]
    raise RuntimeError(f"Trip.com: city '{city}' not found")


def parse(bodies, checkin, checkout, nights, adults):
    rows, seen = [], set()
    for b in bodies:
        try:
            hl = json.loads(b)["data"]["hotelList"]
        except Exception:
            continue
        for h in hl:
            hi = h["hotelInfo"]; hid = hi["summary"]["hotelId"]
            ri = (h.get("roomInfo") or [{}])[0]; pi = ri.get("priceInfo") or {}
            if hid in seen or not pi.get("price") or pi.get("isHiddenPrice"):
                continue
            seen.add(hid)
            ci = hi.get("commentInfo") or {}
            geo = (hi.get("positionInfo") or {}).get("mapCoordinate") or [{}]
            img = (hi.get("hotelImages") or {}).get("url") or ""
            gal = [u for u in ((m.get("url") or "") for m in ((hi.get("hotelImages") or {}).get("multiImgs") or [])[:4]) if u.startswith("http")]
            stay = int(m.group(1)) if (m := re.search(r"(\d+) nuits?", pi.get("priceExplanation") or "")) else nights
            total = float(pi["price"])
            rows.append({"source": "Trip.com", "kind": (hi.get("hotelCategory") or {}).get("categoryName") or "hotel", "name": hi["nameInfo"]["name"], "currency": "EUR",
                         "nights": stay, "price_total": total, "price_night": round(total / stay, 2),
                         "rating": round(NUM(ci["commentScore"]) / 2, 2) if ci.get("commentScore") else None,  # /10
                         "reviews": int(re.sub(r"\D", "", ci["commenterNumber"])) if ci.get("commenterNumber") else None,
                         "stars": (hi.get("hotelStar") or {}).get("star") or None, "taxes_included": "taxes" in (pi.get("priceExplanation") or ""),
                         "lat": geo[0].get("latitude"), "lng": geo[0].get("longitude"), "checkin": checkin, "checkout": checkout,
                         "image": img if img.startswith("http") else None, "images": gal or ([img] if img.startswith("http") else []),
                         "link": f"https://fr.trip.com/hotels/detail/?hotelId={hid}&checkIn={checkin}&checkOut={checkout}&adult={adults}&crn=1&curr=EUR"})
    return rows


def search(city, checkin, checkout, adults=2, scrolls=6):
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    cid, cname = city_id(city)
    url = (f"https://fr.trip.com/hotels/list?city={cid}&cityName={cname}&checkin={checkin}&checkout={checkout}&adult={adults}&children=0&crn=1&curr=EUR&locale=fr-FR")
    _, hits = capture(url, match=("fetchHotelList", "fetchDynamicRefreshList"), wait=30, scrolls=scrolls, until=lambda h: any("fetchHotelList" in u for u, _, _ in h))
    rows = parse([b for _, _, b in hits], checkin, checkout, nights, adults)
    if not rows:
        listed = 0
        for _, _, b in hits:
            try:
                listed = max(listed, len(json.loads(b)["data"]["hotelList"]))
            except Exception:
                pass
        if listed:  # a small town: the list names its hotels but their rates say 'pay at the hotel' (no price), and the price refresh can come back empty
            raise RuntimeError(f"Trip.com: listed {listed} places but showed no price for these dates")
        raise RuntimeError("Trip.com: no hotel list came back (blocked or layout changed?)")
    return rows
