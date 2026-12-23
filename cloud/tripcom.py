"""Trip.com flights (one way): the results page opens straight from a link; the page streams its list from POST .../FlightListSearchSSE (JSON), which is read."""
import json, time
from base import consent, fetch
from airports import code

AIRLINES = {"VY": "Vueling", "FR": "Ryanair", "U2": "easyJet", "W6": "Wizz Air", "W9": "Wizz Air UK", "V7": "Volotea", "AF": "Air France", "TO": "Transavia France", "HV": "Transavia",
            "IB": "Iberia", "I2": "Iberia Express", "UX": "Air Europa", "LH": "Lufthansa", "LX": "Swiss", "KL": "KLM", "SN": "Brussels Airlines", "TP": "TAP Portugal", "BA": "British Airways",
            "AZ": "ITA Airways", "OS": "Austrian", "SK": "SAS", "DY": "Norwegian", "EW": "Eurowings", "VF": "AJet", "TK": "Turkish Airlines", "AT": "Royal Air Maroc", "AH": "Air Algerie",
            "TU": "Tunisair", "EN": "Air Dolomiti", "EI": "Aer Lingus", "A3": "Aegean", "LO": "LOT", "OK": "Czech Airlines", "BT": "airBaltic", "HO": "Juneyao", "NK": "Spirit", "LS": "Jet2", "BE": "Flybe"}


def parse(bodies, link):
    rows, seen = [], set()
    for body in bodies:
        for line in body.split("\n"):
            if not line.startswith("data:"):
                continue
            try:
                d = json.loads(line[5:])
            except Exception:
                continue
            for it in d.get("itineraryList") or []:
                jl = it.get("journeyList") or []
                prices = [p["price"]["totalPrice"] for p in it.get("policies") or [] if p.get("price", {}).get("totalPrice")]
                if not jl or not prices:
                    continue
                secs = [s for s in jl[0].get("transSectionList") or [] if s.get("transportType") == "FLIGHT"]
                if not secs:
                    continue
                names = []
                for s in secs:
                    c = (s.get("flightInfo") or {}).get("airlineCode", "")
                    n = AIRLINES.get(c, c)
                    if n and n not in names:
                        names.append(n)
                dep, arr = secs[0]["departDateTime"][:16].replace(" ", "T"), secs[-1]["arriveDateTime"][:16].replace(" ", "T")
                key = (dep, arr, min(prices), tuple(names))
                if key in seen:
                    continue
                seen.add(key)
                rows.append({"source": "Trip.com", "mode": "plane", "depart": dep, "arrive": arr, "minutes": int(jl[0].get("duration") or 0), "price": float(min(prices)),
                             "changes": max(0, len(secs) - 1), "label": " + ".join(names[:3]) or "Flight", "link": link})
    return rows


def search(origin, dest, date):
    a, b = code(origin), code(dest)
    link = (f"https://fr.trip.com/flights/{a.lower()}-to-{b.lower()}/tickets-{a.lower()}-{b.lower()}?dcity={a.lower()}&acity={b.lower()}&ddate={date}"
            "&triptype=ow&class=y&quantity=1&locale=fr-FR&curr=EUR")
    bodies = []

    def act(page):
        def on(r):
            if "FlightListSearchSSE" in r.url:
                try: bodies.append(r.text())
                except Exception: pass
        page.on("response", on)
        time.sleep(12); consent(page, ("Tout accepter", "Accepter", "Accept all"))
        for _ in range(10):
            if bodies:
                break
            time.sleep(5)
        time.sleep(15)  # the list is streamed in several answers: let them all arrive
        try: page.screenshot(path="res_tripcom.png", timeout=8000)
        except Exception: pass

    fetch(link, act, solve_cf=False)
    rows = parse(bodies, link)
    if not rows:
        raise LookupError(f"Trip.com: no flights returned for {a} → {b} on {date}")
    return rows, f"{len(rows)} flights"
