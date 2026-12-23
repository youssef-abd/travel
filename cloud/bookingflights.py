"""Booking.com flights (one way): the results page opens from a link; the page calls GET flights.booking.com/api/flights/ (JSON 'flightOffers'), which is read."""
import json, time
from base import consent, fetch
from airports import code


def money(m):
    return float(m.get("units", 0)) + float(m.get("nanos", 0)) / 1e9


def parse(offers, link):
    rows = []
    for o in offers:
        segs = o.get("segments") or []
        if not segs:
            continue
        legs = [l for s in segs[:1] for l in s["legs"]]
        names = []
        for l in legs:
            n = (l.get("carriersData") or [{}])[0].get("name") or ""
            if n and n not in names:
                names.append(n)
        rows.append({"source": "Booking.com", "mode": "plane", "depart": segs[0]["departureTime"][:16], "arrive": segs[0]["arrivalTime"][:16],
                     "minutes": int(segs[0].get("totalTime") or 0) // 60, "price": round(money(o["priceBreakdown"]["total"]), 2), "changes": max(0, len(legs) - 1),
                     "label": " + ".join(names[:3]) or "Flight", "link": link})
    return rows


def search(origin, dest, date):
    a, b = code(origin), code(dest)
    link = (f"https://flights.booking.com/flights/{a}.CITY-{b}.CITY/?type=ONEWAY&adults=1&cabinClass=ECONOMY&children=&from={a}.CITY&to={b}.CITY&depart={date}"
            "&sort=PRICE&travelPurpose=leisure&locale=fr&currency=EUR")
    offers = {}

    def act(page):
        def on(r):
            if "flights.booking.com/api/flights/?" in r.url:
                try:
                    for o in json.loads(r.text()).get("flightOffers") or []:
                        offers[o["token"]] = o
                except Exception:
                    pass
        page.on("response", on)
        time.sleep(12); consent(page, ("Accepter", "Accept", "Tout accepter"))
        for _ in range(10):
            if offers:
                break
            time.sleep(5)
        time.sleep(8)
        try: page.screenshot(path="res_booking.png", timeout=8000)
        except Exception: pass

    fetch(link, act, solve_cf=False)
    rows = parse(list(offers.values()), link)
    if not rows:
        raise LookupError(f"Booking.com: no flights returned for {a} → {b} on {date}")
    return rows, f"{len(rows)} flights"
