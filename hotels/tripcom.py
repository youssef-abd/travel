"""Trip.com hotels (fr.trip.com): the list page loads ~10 hotels per scroll through POST /restapi/soa2/34951/fetchHotelList (+ fetchDynamicRefreshList for the first screen), read from the
browser's own calls. Price = whole stay for the room shown, taxes and fees included ('1 chambre x 2 nuits (frais et taxes inclus)'). City id from the open getHotelKeywords call
(plain HTTP, first keyword of type 'CT' = city)."""
import json, re, time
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


ATTEMPTS, PAUSE = 2, 15


def _attempt(cid, cname, checkin, checkout, nights, adults, scrolls):
    url = (f"https://fr.trip.com/hotels/list?city={cid}&cityName={cname}&checkin={checkin}&checkout={checkout}&adult={adults}&children=0&crn=1&curr=EUR&locale=fr-FR")
    html, hits = capture(url, match=("fetchHotelList", "fetchDynamicRefreshList"), wait=30, scrolls=scrolls, until=lambda h: any("fetchHotelList" in u for u, _, _ in h))
    if not any("fetchHotelList" in u for u, _, _ in hits) and ("Trip.com-Verification" in (html or "") or "tripVerify" in (html or "")):
        raise RuntimeError("Trip.com: robot check (a verification page) was shown to this server, so nothing was read")  # measured 2026-12-30: the cloud IP gets it some of the time, for big cities too
    rows = parse([b for _, _, b in hits], checkin, checkout, nights, adults)
    listed = 0
    for _, _, b in hits:
        try:
            listed = max(listed, len(json.loads(b)["data"]["hotelList"]))
        except Exception:
            pass
    return rows, listed


def search(city, checkin, checkout, adults=2, scrolls=6):
    """A small town is random on Trip.com (measured 2027 dates, PC and runner alike): the list names its hotels but their price call comes back empty, or the list call never fires,
    about half the time, and waiting longer or reloading the page does not change it. A fresh browser later does, so up to ATTEMPTS tries 15 s apart; the best one wins.
    A big city is done after the first try (its first list is already priced)."""
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    cid, cname = city_id(city)
    best, listed_max, err = [], 0, None
    for k in range(ATTEMPTS):
        try:
            rows, listed = _attempt(cid, cname, checkin, checkout, nights, adults, scrolls)
        except RuntimeError as e:
            if "HTTP 429" in str(e) or "HTTP 403" in str(e) or "robot check" in str(e):
                raise  # an IP block or a robot check is never retried
            rows, listed, err = [], 0, e
        listed_max = max(listed_max, listed)
        if len(rows) > len(best):
            best = rows
        if best and len(best) >= 0.6 * max(listed_max, 1):
            return best
        if k < ATTEMPTS - 1:
            time.sleep(PAUSE)
    if best:
        return best
    if listed_max:  # the list names its hotels but showed no price for these dates
        raise RuntimeError(f"Trip.com: listed {listed_max} places but showed no price for these dates (after {ATTEMPTS} tries)")
    if err:
        raise err
    raise RuntimeError(f"Trip.com: no hotel list came back after {ATTEMPTS} tries (blocked or layout changed?)")
