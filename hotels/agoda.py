"""Agoda: the search page is an empty shell; the hotels come from POST www.agoda.com/graphql/search (operation 'citySearch', ~50 hotels per page, 700 KB), read from the
browser's own call. Prices: perBook = whole stay, perNight = per night, 'inclusive' = taxes and fees in. City id from Agoda's open suggest API (plain HTTP)."""
import json, re
from datetime import date
from browser import capture


def city_id(city):
    from curl_cffi import requests as C
    r = C.get("https://www.agoda.com/api/cronos/search/GetUnifiedSuggestResult/3/1/1/0/fr-fr/", params={"searchText": city, "origin": "FR"}, impersonate="chrome", timeout=30)
    for v in r.json().get("ViewModelList", []):
        if v.get("CityId") and v.get("CityId") == v.get("ObjectId") and not v.get("ObjectTypeId"):
            return v["CityId"]
    raise RuntimeError(f"Agoda: city '{city}' not found")


def images(p, n=4):
    """the first photos hosted by Agoda itself (it can resize: s=360x270, about 8 KB)"""
    out = []
    for im in ((p["content"].get("images") or {}).get("hotelImages") or []):
        for u in im.get("urls") or []:
            v = u.get("value") or ""
            v = "https:" + v if v.startswith("//") else v
            if "pix8.agoda.net" in v:
                out.append(v + ("&" if "?" in v else "?") + "s=360x270")
                break
        if len(out) >= n:
            break
    return out


def image(p):
    """first photo; the first one of any host if Agoda hosts none itself"""
    got = images(p, 1)
    if got:
        return got[0]
    for im in ((p["content"].get("images") or {}).get("hotelImages") or []):
        for u in im.get("urls") or []:
            v = u.get("value") or ""
            if v:
                return "https:" + v if v.startswith("//") else v
    return None


def parse(body, checkin, checkout, nights):
    props = json.loads(body)["data"]["citySearch"]["properties"]
    rows = []
    for p in props:
        offers = (p.get("pricing") or {}).get("offers") or []
        best = None
        for o in offers:
            for ro in o.get("roomOffers") or []:
                for pr in ro["room"].get("pricing") or []:
                    pb = ((pr.get("price") or {}).get("perBook") or {}).get("inclusive", {}).get("display")
                    pn = ((pr.get("price") or {}).get("perNight") or {}).get("inclusive", {}).get("display")
                    if pb and (best is None or pb < best[0]):
                        best = (pb, pn)
        if not best:
            continue
        info = p["content"]["informationSummary"]
        rev = (p["content"].get("reviews") or {}).get("cumulative") or {}
        canc = ((p["pricing"].get("payment") or {}).get("cancellation") or {}).get("cancellationType")
        page = (info.get("propertyLinks") or {}).get("propertyPage")
        rows.append({"source": "Agoda", "kind": (info.get("accommodation") or {}).get("accommodationName") or "hotel", "name": info["displayName"].strip(), "currency": "EUR",
                     "nights": nights, "price_total": round(best[0], 2), "price_night": round(best[1] or best[0] / nights, 2),
                     "rating": round(rev["score"] / 2, 2) if rev.get("score") else None,  # Agoda scores are /10
                     "reviews": rev.get("reviewCount"), "stars": int(info["rating"]) if (info.get("rating") or 0) >= 1 else None,
                     "lat": (info.get("geoInfo") or {}).get("latitude"), "lng": (info.get("geoInfo") or {}).get("longitude"), "taxes_included": True, "free_cancel": canc == "FreeCancellation",
                     "checkin": checkin, "checkout": checkout, "image": image(p), "images": images(p) or ([image(p)] if image(p) else []), "link": f"https://www.agoda.com{page}" if page else None})
    return rows


def search(city, checkin, checkout, adults=2):
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    cid = city_id(city)
    url = (f"https://www.agoda.com/fr-fr/search?city={cid}&checkIn={checkin}&checkOut={checkout}&rooms=1&adults={adults}&children=0&currency=EUR&los={nights}")
    done = lambda hits: any("graphql/search" in u and '"citySearch"' in b[:300] and len(b) > 100000 for u, _, b in hits)
    _, hits = capture(url, match=("graphql/search",), wait=40, until=done)
    bodies = [b for u, _, b in hits if '"citySearch"' in b[:300] and len(b) > 100000]
    if not bodies:
        raise RuntimeError("Agoda: the search call returned no hotels (blocked or layout changed?)")
    rows = parse(max(bodies, key=len), checkin, checkout, nights)
    if not rows:
        raise RuntimeError("Agoda: no hotel with a price for those dates")
    return rows
