"""Flixbus: public JSON API, no session needed."""
import datetime
from curl_cffi import requests as C

API = "https://global.api.flixbus.com/search"


def _city(q):
    r = C.get(f"{API}/autocomplete/cities", params={"q": q, "lang": "fr", "flixbus_cities_only": "false"}, impersonate="chrome", timeout=25)
    r.raise_for_status()
    j = r.json()
    if not j:
        raise LookupError(f"Flixbus: no city '{q}'")
    return j[0]["id"], j[0]["name"]


def search(origin, dest, date):
    (oid, _), (did, _) = _city(origin), _city(dest)
    d = datetime.date.fromisoformat(date)
    r = C.get(f"{API}/service/v4/search", params={
        "from_city_id": oid, "to_city_id": did, "departure_date": d.strftime("%d.%m.%Y"), "products": '{"adult":1}',
        "currency": "EUR", "locale": "fr", "search_by": "cities", "include_after_midnight_rides": 1}, impersonate="chrome", timeout=30)
    r.raise_for_status()
    link = f"https://shop.global.flixbus.com/search?departureCity={oid}&arrivalCity={did}&rideDate={d.strftime('%d.%m.%Y')}&adult=1&_locale=fr"
    j = r.json()
    names = {k: v.get("name", "") for k, v in (j.get("stations") or {}).items()}
    rows = []
    for trip in j.get("trips", []):
        for v in trip.get("results", {}).values():
            if v.get("status") != "available":
                continue
            dur = v["duration"]
            rows.append({"source": "Flixbus", "mode": "bus", "depart": v["departure"]["date"], "arrive": v["arrival"]["date"],
                         "minutes": dur["hours"] * 60 + dur["minutes"], "price": v["price"]["total"],
                         "changes": max(len(v.get("legs", [])) - 1, 0), "label": "Flixbus", "link": link,
                         "from": names.get(v["departure"].get("station_id"), ""), "to": names.get(v["arrival"].get("station_id"), "")})
    return rows
