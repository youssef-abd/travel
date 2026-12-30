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


ATTEMPTS, WAITS, BUDGET_S = 4, (45, 90, 150), 20 * 60  # fresh browser per attempt; growing pauses so a Cloudflare hold on the runner IP can lapse; never more than ~20 min in total


FAST_ATTEMPTS, FAST_WAITS, FAST_BUDGET_S = 2, (10,), 180  # HOTELS_FAST=1 (the hosted page run): at most two tries and about three minutes in all, then whatever pages answered is the result


def _has_cards(body):
    import json
    try:
        return bool(_cards(json.loads(body)))
    except Exception:
        return False


def search(city, checkin, checkout, adults=2):
    """Retries until every result page (1-5, 20 hotels each, or fewer when the city has fewer pages) has answered, or ATTEMPTS / BUDGET_S run out.
    Each attempt opens a fresh browser and only asks for the pages still missing (answers of earlier attempts are kept); an attempt that saw nothing at all
    (Cloudflare, blocked) waits longer before the next one. The parser drops duplicate hotels, so merging attempts is safe. Returns the rows it has (partial when it gave up)."""
    import os, time
    attempts, waits, budget = (FAST_ATTEMPTS, FAST_WAITS, FAST_BUDGET_S) if os.environ.get("HOTELS_FAST") else (ATTEMPTS, WAITS, BUDGET_S)
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    code, _ = destination(city)
    url = (f"https://www.lastminute.com/s/tsx?destination={quote(code)}&dateFrom={checkin}&dateTo={checkout}&pageType=search&searchMode=HO&sort=recommended"
           f"&source=csw&businessProfileId=HOLIDAYSLASTMINUTECOUK&adults={adults}")
    t0, bodies, status, last = time.time(), [], {}, "no attempt ran"  # status[n] = "ok" (page n answered with hotels) | "na" (the site has no page n) | "fail"
    PAGES = (2, 3, 4, 5, 1)
    for attempt in range(1, attempts + 1):
        todo = [n for n in PAGES if status.get(n) not in ("ok", "na")]
        if not todo:
            break
        before = dict(status)
        walk = [n for n in range(2, max([n for n in todo if n > 1] or [1]) + 1)] + ([1] if 1 in todo else [])  # click through 2..N in order (the pager may only show neighbours)

        def pages(page, hits):
            try:
                page.wait_for_selector('button[aria-label="Page 2"]', timeout=20000)
            except Exception:
                pass
            gone = False
            for n in walk:
                if gone and n > 1:  # an earlier page button never appeared: the site has no later page either
                    if n in todo:
                        status[n] = "na"
                    continue
                btn = page.locator(f'button[aria-label="Page {n}"]')
                try:
                    btn.first.wait_for(state="attached", timeout=8000)  # the pager re-renders after a click: a button missing for an instant is not "no such page"
                except Exception:
                    gone = n > 1
                    if n in todo and n > 1:
                        status[n] = "na"
                    continue
                for _ in range(3):  # a click can miss (overlay, slow render): retry, and wait for ITS answer instead of a fixed sleep
                    before = len(hits)
                    try:
                        b = btn.first
                        b.scroll_into_view_if_needed(timeout=5000); b.click(timeout=5000)
                    except Exception:
                        page.wait_for_timeout(3000); continue
                    for _ in range(20):
                        if len(hits) > before:
                            break
                        page.wait_for_timeout(1000)
                    if any(_has_cards(h[2]) for h in hits[before:]):
                        if n in todo:
                            status[n] = "ok"
                        break
                else:
                    if n in todo:
                        status[n] = "fail"
                page.wait_for_timeout(1000)
        try:
            page_html, hits = capture(url, match=("/s/tsx/api/search/searchPageData", "/s/tsx/api/search/products"), wait=15, cloudflare=True, essential_cookies=r"Reject non-essential|Reject all", after=pages, headful=False, pump=True)
        except Exception as e:
            page_html, hits, last = "", [], f"{type(e).__name__}: {str(e)[:100]}"
        got = [b for _, _, b in hits if _has_cards(b)]
        if not got:
            status.clear(); status.update(before)  # this attempt saw nothing (blocked page, so no pager either): its "no such page" marks mean nothing, keep what earlier attempts proved
        bodies += got
        rows = parse(bodies, checkin, checkout, nights, adults)
        if not hits:
            import re
            title = (re.findall(r"<title>(.*?)</title>", page_html or "", re.S) or ["no title"])[0][:60]
            last = last if page_html == "" else f"page title {title!r}, no search calls seen, {len(page_html)} bytes"
        missing = [n for n in PAGES if status.get(n) not in ("ok", "na")]
        print(f"lastminute attempt {attempt}/{attempts}: {len(rows)} hotels, pages ok={sorted(n for n, v in status.items() if v == 'ok')} missing={sorted(missing)} ({int(time.time() - t0)} s)", flush=True)
        if rows and not missing:
            return rows
        if attempt < attempts and time.time() - t0 + waits[attempt - 1] < budget:
            time.sleep(waits[attempt - 1] if not rows else waits[attempt - 1] // 3)
        else:
            break
    rows = parse(bodies, checkin, checkout, nights, adults)
    if not rows:
        raise RuntimeError(f"Lastminute: no hotel cards came back after {attempt} attempts ({last})")
    print(f"lastminute: gave up with {len(rows)} hotels, pages still missing: {[n for n in PAGES if status.get(n) not in ('ok', 'na')]}", flush=True)
    return rows
