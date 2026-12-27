"""Lastminute.com hotels. The site sits behind Cloudflare (plain HTTP = 403), the stealth browser passes it (browser.capture(cloudflare=True)).
City code from the site's own open suggestion API (assets.staticroot.com/prompter, plain HTTP, any city); the results link
  /s/tsx?destination=<code>&dateFrom=&dateTo=&pageType=search&searchMode=HO&...  is server-rendered (first 20 hotels) and the numbered page buttons fire /s/tsx/api/search/searchPageData (20 hotels a call, 300+ in a big city).
Prices: Lastminute's UK profile prices in GBP but gives the same total in EUR itself (`price.total.priceEur`), no conversion done here. Whole stay. Guest rating is 0-100 (/20)."""
import re
from datetime import date
from urllib.parse import quote

from browser import capture

SUGGEST = "https://assets.staticroot.com/prompter/api/v2/hints/destinations/en-GB"


def _norm(s):
    import place
    return re.sub(r"[^a-z]", "", place.ascii_name(s or "").lower())


def destination(city):
    """(code, name) of the city on Lastminute, e.g. ('TOR-5513', 'Lyon'). Raises when the suggestion list has no matching city/region."""
    from curl_cffi import requests as C
    names = [city]
    try:
        import place
        names.append(place.resolve(city)["name_en"])
    except Exception:
        pass
    for phrase in dict.fromkeys(names):
        items = C.get(SUGGEST, params={"phrase": phrase, "purpose": "Standalone", "source": "geodb", "simpleSearch": "true"}, impersonate="chrome", timeout=30).json().get("items", [])
        cands = [x for x in items if x.get("type") in ("Region", "City") and x.get("subtype") != "Neighbourhood" and _norm(x.get("name")) in (_norm(n) for n in names)]
        cands = cands or [x for x in items if x.get("type") in ("Region", "City") and _norm(x.get("name")) in (_norm(n) for n in names)]
        if cands:
            return cands[0]["code"], cands[0]["name"]
    raise RuntimeError(f"Lastminute: no destination matching '{city}'")


def _cards(o):
    """The dealCards list, wherever the response nests it."""
    if isinstance(o, dict):
        if isinstance(o.get("dealCards"), list):
            return o["dealCards"]
        for v in o.values():
            r = _cards(v) if isinstance(v, (dict, list)) else None
            if r:
                return r
    elif isinstance(o, list):
        for v in o:
            r = _cards(v) if isinstance(v, (dict, list)) else None
            if r:
                return r
    return []


def parse(bodies, checkin, checkout, nights, adults):
    import json
    rows, seen = [], set()
    for b in bodies:
        try:
            cards = _cards(json.loads(b))
        except Exception:
            continue
        for c in cards:
            p = c.get("product") or {}
            a, price = p.get("accommodation") or {}, ((p.get("rate") or {}).get("price") or {}).get("total") or {}
            hid = a.get("hotelId")
            total = price.get("priceEur")
            if hid in seen or not total or (p.get("dates") or {}).get("soldOut"):
                continue
            seen.add(hid)
            rating = a.get("rating")
            rows.append({"source": "lastminute", "kind": a.get("type") or "hotel", "name": a.get("name"), "currency": "EUR", "nights": nights,
                         "price_total": round(float(total), 2), "price_night": round(float(total) / nights, 2),
                         "rating": round(rating / 20, 2) if rating else None, "reviews": a.get("reviewsNum") or None, "stars": a.get("stars") or None,
                         "free_cancel": bool(((p.get("rate") or {}).get("features") or {}).get("cancellation")),
                         "lat": a.get("latitude"), "lng": a.get("longitude"), "hotel_id": hid,
                         "link": f"https://www.lastminute.com/s/tsx/{hid}?{c.get('deepLink')}"})
    return rows


def search(city, checkin, checkout, adults=2):
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    code, _ = destination(city)
    url = (f"https://www.lastminute.com/s/tsx?destination={quote(code)}&dateFrom={checkin}&dateTo={checkout}&pageType=search&searchMode=HO&sort=recommended"
           f"&source=csw&businessProfileId=HOLIDAYSLASTMINUTECOUK&adults={adults}")
    def pages(page, hits):  # the first 20 hotels sit in the page's own data stream; the numbered buttons fire the clean products call (20 per page)
        import time
        got = lambda: sum(1 for u, _, _ in hits if "/s/tsx/api/search/" in u)
        for n in (2, 3, 4, 5, 1):
            for _ in range(3):  # a click can miss (overlay, slow render): retry, and wait for ITS answer instead of a fixed sleep
                before = got()
                try:
                    b = page.locator(f'button[aria-label="Page {n}"]').first
                    b.scroll_into_view_if_needed(timeout=5000); b.click(timeout=5000)
                except Exception:
                    time.sleep(3); continue
                for _ in range(20):
                    if got() > before:
                        break
                    time.sleep(1)
                if got() > before:
                    break
            time.sleep(1)
    page_html, hits = capture(url, match=("/s/tsx/api/search/searchPageData", "/s/tsx/api/search/products"), wait=15, cloudflare=True, essential_cookies=r"Reject non-essential|Reject all", after=pages, headful=False)
    rows = parse([b for _, _, b in hits], checkin, checkout, nights, adults)
    if not rows:
        import re
        title = (re.findall(r"<title>(.*?)</title>", page_html or "", re.S) or ["no title"])[0][:60]
        raise RuntimeError(f"Lastminute: no hotel cards came back (page title {title!r}, {len(hits)} search calls seen, {len(page_html or '')} bytes)")
    return rows
