"""Google Flights (one way, every airline it knows): plain HTTP, no browser. The results page is fetched with a consent cookie and a hand-built
'tfs' query; every flight sits in the page as an accessibility label ('From 62 euros. Nonstop flight with Vueling. Leaves ... at 9:55 PM on ...')."""
import base64, datetime, html, re
from airports import code

COOKIE = "SOCS=CAESEwgDEgk0ODE3Nzk3MjQaAmVuIAEaBgiA_LyaBg; CONSENT=PENDING+987"  # the 'accept' choice of Google's consent page
LABEL = re.compile(r'aria-label="(From [\d,\.]+ euros[^"]*)"')
FLIGHT = re.compile(
    r"From ([\d,\.]+) euros\.(?:[^.]*\.)? ?(Nonstop|\d+ stops?) flight with ([^.]+)\.(?: Operated by [^.]*\.)? ?Leaves (.+?) at (\d{1,2}:\d\d\s?[AP]M) on [A-Za-z]+, ([A-Za-z]+ \d+)"
    r" and arrives at (.+?) at (\d{1,2}:\d\d\s?[AP]M) on [A-Za-z]+, ([A-Za-z]+ \d+)\. Total duration (?:(\d+) hr)?\s?(?:(\d+) min)?")


def tfs(a, b, date):
    air = lambda c: b"\x12\x03" + c.encode()
    fd = b"\x12\x0a" + date.encode() + b"\x6a\x05" + air(a) + b"\x72\x05" + air(b)
    info = b"\x1a" + bytes([len(fd)]) + fd + b"\x42\x01\x01" + b"\x48\x01" + b"\x98\x01\x02"
    return base64.b64encode(info).decode()


def when(day, clock, year):
    d = datetime.datetime.strptime(f"{day} {year} {clock.replace(chr(0x202f), ' ').strip()}", "%B %d %Y %I:%M %p")
    return d


def parse(page, date, link):
    year = int(date[:4]); rows, seen = [], set()
    for raw in LABEL.findall(page):
        t = html.unescape(raw).replace("\u202f", " ").replace("\xa0", " ")
        m = FLIGHT.search(t)
        if not m:
            continue
        price, stops, air, _, c1, d1, _, c2, d2, hh, mm = m.groups()
        dep = when(d1, c1, year)
        arr = when(d2, c2, year)
        if arr < dep - datetime.timedelta(days=1):
            arr = arr.replace(year=year + 1)
        mins = int(hh or 0) * 60 + int(mm or 0)
        key = (dep, arr, price, air)
        if key in seen:
            continue
        seen.add(key)
        rows.append({"source": "Google Flights", "mode": "plane", "depart": dep.strftime("%Y-%m-%dT%H:%M"), "arrive": arr.strftime("%Y-%m-%dT%H:%M"), "minutes": mins,
                     "price": float(price.replace(",", "")), "changes": 0 if stops == "Nonstop" else int(stops.split()[0]), "label": air.strip(), "link": link})
    return rows


def search(origin, dest, date):
    from curl_cffi import requests as C
    a, b = code(origin), code(dest)
    link = f"https://www.google.com/travel/flights?tfs={tfs(a, b, date)}&hl=en-US&curr=EUR"
    r = C.get(link, impersonate="chrome", headers={"cookie": COOKIE, "accept-language": "en-US,en;q=0.9"}, timeout=40)
    if r.status_code != 200:
        raise RuntimeError(f"Google Flights answered HTTP {r.status_code}")
    if "Before you continue" in r.text[:6000]:
        raise RuntimeError("BLOCKED: Google asks for cookie consent again (cookie no longer accepted)")
    if "<title>Verifying" in r.text[:3000]:
        raise RuntimeError("BLOCKED: Google shows its 'Verifying...' bot check to this IP (datacenter); not bypassed")
    rows = parse(r.text, date, link)
    if not rows:
        title = re.search(r"<title>(.*?)</title>", r.text, re.S)
        open("res_googleflights.txt", "w", encoding="utf-8").write(r.text[:4000])  # debug sample for the artifact
        raise LookupError(f"Google Flights: no flights returned for {a} → {b} on {date} (page {len(r.text)} bytes, title {title.group(1)[:60] if title else None!r}, {r.text.count('euros')} 'euros')")
    return rows, f"{len(rows)} flights"
