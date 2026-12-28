"""Google Hotels (aggregates Booking, Expedia, the hotels' own sites...) in the stealth browser. Plain HTTP stopped working 2026-12-27: Google now serves a
JavaScript shell with no hotel data, so the page has to be rendered. The city is the only place name used: /travel/hotels/<city> (any city, never fixed).
Google ignores a dates= parameter on that page (every card is then priced for 1 night on the default date), so the dates go in the page's own `ts=` token:
load once, read the ts= from a card link, swap the check-in / check-out / nights bytes for the requested ones, reload in the same browser.
About 3 loads in 10 hit a Google HTTP 500 page, so a failed load is retried (fresh browser, at most 4 attempts, 15 s apart; never on a bot check).
Each card has the cheapest offer: 'Prix total de 138 EUR / 2 nuits (taxes et frais compris)'. Cards carry no coordinates and no star class."""
import base64, html, re, time
from datetime import date
from urllib.parse import quote

NUM = lambda s: float(re.sub(r"[^\d,\.]", "", s.replace("\xa0", "").replace(" ", "")).replace(",", "."))
ATTEMPTS, WAIT = 4, 15
DATE_BLOCK = re.compile(rb"\x0a\x07\x08(..)\x10(.)\x18(.)\x12\x07\x08(..)\x10(.)\x18(.)\x18(.)", re.S)  # check-in y/m/d, check-out y/m/d, nights


def _varint(n):
    out = bytearray()
    while True:
        x, n = n & 0x7F, n >> 7
        out.append(x | 0x80 if n else x)
        if not n:
            return bytes(out)


def patch_ts(ts, checkin, checkout, nights):
    """Return the ts= token with the check-in / check-out / nights replaced. Same length (year, month, day, nights are all 1 or 2 byte varints)."""
    raw = bytearray(base64.urlsafe_b64decode(ts + "=" * (-len(ts) % 4)))
    m = DATE_BLOCK.search(bytes(raw))
    if not m:
        raise RuntimeError("Google ts token has no date block (layout changed?)")
    (y1, m1, d1), (y2, m2, d2) = [tuple(int(x) for x in s.split("-")) for s in (checkin, checkout)]
    new = (b"\x0a\x07\x08" + _varint(y1) + b"\x10" + _varint(m1) + b"\x18" + _varint(d1) + b"\x12\x07\x08" + _varint(y2) + b"\x10" + _varint(m2)
           + b"\x18" + _varint(d2) + b"\x18" + _varint(nights))
    if len(new) != len(m.group(0)):
        raise RuntimeError("date block changed length")
    raw[m.start():m.end()] = new
    return base64.urlsafe_b64encode(bytes(raw)).decode().rstrip("=")


def parse(page, checkin, checkout, nights):
    rows, seen = [], set()
    for block in page.split('<a class="PVOOXe"')[1:]:
        name = re.search(r'aria-label="([^"]+)"', block)
        if not name:
            continue
        name = html.unescape(name.group(1)).strip()
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " | ", block))).replace("\xa0", " ").replace("\u202f", " ")
        text = re.sub(r"(\| )+", "| ", text)
        tot = re.search(r"Prix total de ([\d ,\.]+) € \| (\d+) nuits?", text)
        if not tot or name in seen:
            continue
        seen.add(name)
        total, n = NUM(tot.group(1)), int(tot.group(2))
        raw = html.unescape(block[:60000]).replace("\xa0", " ").replace("\u202f", " ")  # the rating is in an aria-label, which the tag strip removes
        rating = re.search(r"([\d,\.]+) étoiles sur 5 d'après ([\d ]+) avis", raw)
        link = re.search(r'data-href="(/entity/[^"]+)"', block)
        gal = []  # the card's carousel: each photo is a src, a data-src (not loaded yet) or the first URL of a srcset
        for tag in re.findall(r"<img[^>]*>", block):
            m = re.search(r'\s(?:data-src|src)="(https://lh3\.googleusercontent\.com/[^"]+)"', tag) or re.search(r'\ssrcset="(https://lh3\.googleusercontent\.com/[^ "]+)', tag)
            u = html.unescape(m.group(1)) if m else None
            if u and u not in gal:
                gal.append(u)
        gal = gal[:4]
        rows.append({"source": "Google Hotels", "kind": "hotel", "name": name, "currency": "EUR", "nights": n,
                     "price_total": total, "price_night": round(total / n, 2),
                     "rating": NUM(rating.group(1)) if rating else None, "reviews": int(re.sub(r"\D", "", rating.group(2))) if rating else None,
                     "stars": None, "checkin": checkin, "checkout": checkout, "image": gal[0] if gal else None, "images": gal,
                     "link": "https://www.google.com/travel/hotels" + link.group(1) if link else None})
    return rows


def _cards(page):
    try:
        return page.locator("a.PVOOXe").count()
    except Exception:
        return 0


def _wait_cards(page, tries=8):
    for _ in range(tries):
        time.sleep(3)
        if "consent" in page.url:  # Google's EU consent page: 'reject all' (never 'accept')
            for lab in ("Tout refuser", "Reject all"):
                try:
                    page.get_by_role("button", name=lab).first.click(timeout=3000)
                    break
                except Exception:
                    pass
        if _cards(page) >= 8:
            return True
    return False


def _attempt(city, checkin, checkout, nights):
    from browser import capture
    state = {}

    def step(page, hits):
        if not _wait_cards(page):
            state["why"] = "first page had no hotel cards (Google HTTP 500 page)"
            return
        m = re.search(r"[?&]ts=([A-Za-z0-9_\-]{20,})", html.unescape(page.content()))
        if not m:
            state["why"] = "no ts= token in the card links"
            return
        ts = patch_ts(m.group(1), checkin, checkout, nights)
        page.goto(f"https://www.google.com/travel/hotels/{quote(city)}?hl=fr&curr=EUR&dates={checkin},{checkout}&ts={ts}", wait_until="domcontentloaded")
        if not _wait_cards(page):
            state["why"] = "dated page had no hotel cards"

    page_html, _ = capture(f"https://www.google.com/travel/hotels/{quote(city)}?hl=fr&curr=EUR&q={quote(city)}&dates={checkin},{checkout}",
                           wait=2, after=step)
    return page_html, state.get("why")


def search(city, checkin, checkout, adults=2):
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    why = "no attempt"
    for i in range(ATTEMPTS):
        if i:
            time.sleep(WAIT)
        try:
            page_html, why = _attempt(city, checkin, checkout, nights)
        except Exception as e:
            why = f"{type(e).__name__}: {str(e)[:120]}"
            if re.search(r"(?i)captcha|unusual traffic|BLOCKED", why):
                raise RuntimeError("BLOCKED: " + why)
            continue
        if why:
            continue
        rows = parse(page_html, checkin, checkout, nights)
        bad = [r for r in rows if r["nights"] != nights]
        if len(rows) >= 5 and not bad:
            return rows
        why = f"{len(rows)} rows, {len(bad)} priced for the wrong number of nights"
    raise RuntimeError(f"Google Hotels: no usable page after {ATTEMPTS} attempts ({why})")
