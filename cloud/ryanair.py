"""Ryanair flights (one way): its results page opens straight from a link (real airports, no city codes) and each flight card is read from the page text."""
import re, time
from base import consent, fetch, norm, num, stamp
from airports import code

AIRPORTS = {"PAR": ["BVA"], "LON": ["STN", "LGW"], "MIL": ["BGY", "MXP"], "ROM": ["CIA", "FCO"], "BRU": ["CRL"], "STO": ["NYO"], "BUH": ["OTP"], "BER": ["BER"],
            "VCE": ["TSF", "VCE"], "TRN": ["TRN"], "BLQ": ["BLQ"], "NAP": ["NAP"], "FLR": ["PSA", "FLR"], "FRA": ["HHN", "FRA"], "CGN": ["CGN"], "HAM": ["HAM"],
            "ATH": ["ATH"], "IST": ["SAW", "IST"], "KRK": ["KRK"], "WAW": ["WMI", "WAW"], "PRG": ["PRG"], "BUD": ["BUD"], "EDI": ["EDI"], "MAN": ["MAN"]}
CARD = re.compile(r"(\d\d:\d\d) \| [^|]+ \| FR ?\d+ \| ([^|]+) \| (\d\d:\d\d) \| [^|]+ \|((?:(?! FR ?\d+ \|).)*?)(\d[\d ]*,\d\d) €")


def airports(c):
    return AIRPORTS.get(c, [c])


def parse(text, date, link):
    rows, seen = [], set()
    for m in CARD.finditer(norm(text)):
        dep, dur, arr, _, price = m.groups()
        h = re.search(r"(\d+)\s*h", dur); mi = re.search(r"(\d+)\s*m", dur)
        mins = (int(h.group(1)) if h else 0) * 60 + (int(mi.group(1)) if mi else 0)
        d = stamp(date, dep)
        a = stamp(date, arr) if arr >= dep else stamp(date, arr, 24 * 60)  # arrival clock after midnight = next day
        key = (d, a, price)
        if key in seen:
            continue
        seen.add(key)
        rows.append({"source": "Ryanair", "mode": "plane", "depart": d, "arrive": a, "minutes": mins, "price": num(price), "changes": 0, "label": "Ryanair", "link": link})
    return rows


def search(origin, dest, date):
    a, b = code(origin), code(dest)
    pairs = [(x, y) for x in airports(a) for y in airports(b) if x != y][:3]
    rows, texts, links = [], [], []

    def url(x, y):
        return (f"https://www.ryanair.com/fr/fr/trip/flights/select?adults=1&teens=0&children=0&infants=0&dateOut={date}&isConnectedFlight=false&discount=0"
                f"&isReturn=false&promoCode=&originIata={x}&destinationIata={y}")

    def act(page):
        for i, (x, y) in enumerate(pairs):
            if i:
                page.goto(url(x, y))
            time.sleep(10)
            if not i:
                consent(page, ("Non, merci",))
            for _ in range(6):
                t = page.inner_text("body")
                if " € " in norm(t) + " " or "Aucun vol" in t or "aucun vol" in t:
                    break
                time.sleep(4)
            time.sleep(3)
            texts.append(page.inner_text("body")); links.append(url(x, y))

    fetch(url(*pairs[0]), act, solve_cf=False)
    for t, l in zip(texts, links):
        rows += parse(t, date, l)
    if not rows:
        raise LookupError(f"Ryanair: no flights returned for {a} → {b} on {date}")
    return rows, f"{len(rows)} flights"
