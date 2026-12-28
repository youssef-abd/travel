"""Trivago (meta-search over ~260 sellers): dated whole-stay prices, any city.
Why the earlier attempts gave only a month 'from' price: a results link loaded with dates runs the SEO search (searchType SINGLE_POLL_NO_DEALS, deals = null).
The dated deals (searchType MULTI_POLL_WITH_DEALS, polled several times until pollData is null) only start when the dates are picked in the page's own calendar, so the adapter
drives the form like a visitor: types the city, takes the first suggestion, Search, picks the two days in the calendar, then reads the page's own accommodationSearchQuery answers.
Replaying those calls over plain HTTP = Akamai 'Access Denied', so it is browser only (PC). Price = `allInPricePerStay` (whole stay, taxes and fees included); the seller's name comes from
the page's getAdvertiserDetails calls (a seller whose card was not rendered keeps `seller #id`)."""
import json, re
import time
from datetime import date

from browser import capture


KINDS = {2: "hotel", 6: "apartHotel", 8: "apartment", 9: "hostel"}  # Trivago's accommodation type ids (ns 101)


def _norm(s):
    import place
    return re.sub(r"[^a-z]", "", place.ascii_name(s or "").lower())


def _drive(city, checkin, checkout, pages):
    _drive.err = None
    def after(page, hits):
        try:
            _flow(page)
        except Exception as e:  # Scrapling would swallow it: keep it for the error message
            _drive.err = f"{type(e).__name__}: {str(e)[:900]} (page {page.url[:80]})"

    def _flow(page):
        # the cookie dialog (Usercentrics) can still be loading when the helper looked for it: wait for it here, click ONLY the essential-cookies button
        for _ in range(8):
            if not page.locator("#usercentrics-cmp-ui button:visible").count():
                if _ >= 2:
                    break
                time.sleep(2); continue
            try:
                page.locator("#usercentrics-cmp-ui button:visible").filter(has_text=re.compile(r"essentiels uniquement|essential cookies only|essential only|Refuser|Deny", re.I)).first.click(timeout=3000); time.sleep(2)
            except Exception:
                time.sleep(2)
        page.locator("#input-auto-complete").first.click(timeout=6000)
        page.keyboard.press("Control+A"); page.keyboard.type(city, delay=180); time.sleep(4)
        try:  # click the first suggestion row that starts with the city (keys alone did not pick it on the English page the cloud sees)
            page.locator('li[data-testid="suggested-item"]').filter(has_text=re.compile(re.escape(city.split()[0]), re.I)).first.click(timeout=5000)
        except Exception:
            page.keyboard.press("ArrowDown"); page.keyboard.press("Enter")
        time.sleep(2)

        def pick_days():
            for day in (checkin, checkout):
                sel = f'[data-testid="valid-calendar-day-{day}"]'
                for _ in range(16):
                    if page.locator(sel).count():
                        break
                    page.locator('[data-testid="calendar-button-next"]').first.click(timeout=4000); time.sleep(0.7)
                page.locator(sel).first.click(timeout=5000); time.sleep(1)

        def search():
            for _ in range(3):  # after the second date a guests panel opens: the first click may only close it, so click until the page leaves the home page
                page.get_by_role("button", name=re.compile("Rechercher|Search", re.I)).first.click(timeout=5000); time.sleep(6)
                if "search=" in page.url or "/lm/" in page.url or "/srl" in page.url:
                    break
            else:  # still on the home page: submit from the destination box too, then give up loudly
                try:
                    page.locator("#input-auto-complete").first.press("Enter"); time.sleep(8)
                except Exception:
                    pass
                if not ("search=" in page.url or "/lm/" in page.url or "/srl" in page.url):
                    raise RuntimeError("the Search button did not leave the home page")
            time.sleep(6)

        if page.locator('[data-testid="calendar-button-next"]').count():  # page variant (seen from the cloud IP): the calendar opens right after the city, dates first
            pick_days()
            try:
                search()
            except Exception:  # the search may already have started by itself once the second date is chosen
                time.sleep(10)
        else:  # page variant seen from the PC: Search first, the calendar opens on the results page
            search(); pick_days()
        time.sleep(13)  # the deal polls run for ~10 s
        for _ in range(pages - 1):
            try:
                page.locator('[data-testid="next-result-page"]').first.click(timeout=4000); time.sleep(13)
            except Exception:
                break
    return after


def parse(hits, city, checkin, checkout, nights, adults=2):
    names, best = {}, {}
    for url, post, body in hits:
        try:
            d = json.loads(body)["data"]
        except Exception:
            continue
        if "getAdvertiserDetails" in url:
            for a in d["getAdvertiserDetails"]["advertiserDetails"]:
                names[a["nsid"]["id"]] = a["translatedName"]["value"]
        elif "accommodationSearchQuery" in url and '"MULTI_POLL_WITH_DEALS"' in post:
            for a in d["accommodationSearchResponse"]["accommodations"]:
                if (a.get("deals") or {}).get("best"):
                    best[a["id"]] = a  # later polls overwrite earlier ones with the settled price
    rows = []
    for a in best.values():
        s, deal = a["staticAccommodationDetails"], a["deals"]["best"]
        total = (deal.get("allInPricePerStay") or {}).get("amount") or (deal.get("pricePerStayObject") or {}).get("amount")
        if not total:
            continue
        rr = s.get("reviewRating") or {}
        stars = (s.get("hotelClassification") or {})
        seller = names.get(deal["advertiserDetails"]["nsid"]["id"]) or f"seller #{deal['advertiserDetails']['nsid']['id']}"
        coords = s.get("coordinates") or {}
        slug = (s.get("userFriendlyUrl") or {}).get("url") or ""
        ipath = (s.get("mainImageObject") or {}).get("path") or ""
        img = "https://imgcy.trivago.com/c_fill,d_dummy.jpeg,e_sharpen:60,f_auto,h_240,q_auto,w_360" + ipath if ipath.startswith("/") else None
        rows.append({"source": "Trivago", "kind": KINDS.get(s["typeObject"]["nsid"]["id"], "other"), "name": s["translatedName"]["value"], "currency": "EUR", "nights": nights,
                     "price_total": float(total), "price_night": round(float(total) / nights, 2), "best_seller": seller,
                     "rating": round(float(rr["formattedRating"]) / 2, 2) if rr.get("formattedRating") else None, "reviews": rr.get("reviewsCount"),
                     "stars": _stars(stars), "taxes_included": True, "lat": coords.get("latitude"), "lng": coords.get("longitude"),
                     "locality": (s.get("locality") or {}).get("translatedName", {}).get("value"), "image": img,
                     "link": f"https://www.trivago.fr{slug.split('?')[0]};dr-{checkin.replace('-', '')}-{checkout.replace('-', '')};rc-1-{adults}" if slug else None})
    return rows


def _stars(c):
    for v in c.values() if isinstance(c, dict) else []:
        if isinstance(v, (int, float)) and 1 <= v <= 5:
            return int(v)
    return None


def search(city, checkin, checkout, adults=2, pages=2):
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    _, hits = capture("https://www.trivago.fr/", match=("accommodationSearchQuery", "getAdvertiserDetails"), wait=8, essential_cookies=r"essentiels uniquement|essential cookies only|essential only",
                      after=_drive(city, checkin, checkout, pages))
    rows = parse(hits, city, checkin, checkout, nights, adults)
    if not rows:
        seen = [re.search(r'"searchType":"(\w+)"', p).group(1) + "/" + str(len(b) // 1000) + "kB" for u, p, b in hits if "accommodationSearchQuery" in u and re.search(r'"searchType":"(\w+)"', p)]
        raise RuntimeError(f"Trivago: no dated deals came back ({getattr(_drive, 'err', None) or 'no error in the form flow'}; {len(hits)} calls seen, search calls: {seen or 'none'}; blocked, calendar changed or the city suggestion was wrong?)")
    import place
    want = {_norm(city), _norm(place.resolve(city)["name_en"])}
    here = [r for r in rows if _norm(r.get("locality")) in want]
    if len(here) < len(rows) / 2:
        raise RuntimeError(f"Trivago: first suggestion for '{city}' was not the city (hotels are in {rows[0].get('locality')})")
    return rows
