"""Booking.com: its search page is server-rendered (20 cards, whole-stay price for the dates, taxes included) but behind an AWS WAF challenge that only a real browser passes
(plain HTTP = HTTP 202 + 8 KB challenge page). One page = 20 hotels, apartments and hostels (offset=25 would give the next 25: not used)."""
import html, re
from datetime import date
from urllib.parse import quote
from browser import capture

NUM = lambda s: float(re.sub(r"[^\d,.]", "", s.replace("\xa0", "").replace("\u202f", "").replace(" ", "")).replace(",", "."))


def parse(page, checkin, checkout, nights, adults):
    rows = []
    geo = {m.group(3): (float(m.group(1)), float(m.group(2))) for m in re.finditer(r'"latitude":(-?[\d.]+),"longitude":(-?[\d.]+)\},"pageName":"([^"]+)"', page)}  # pageName -> (lat, lng)
    for c in page.split('data-testid="property-card"')[1:]:
        name = re.search(r'data-testid="title"[^>]*>([^<]+)<', c)
        price = re.search(r'data-testid="price-and-discounted-price"[^>]*>([^<]+)<', c)
        if not name or not price:
            continue
        link = re.search(r'href="(https://www\.booking\.com/hotel/[^"?]+)', c)
        rev = re.search(r"Avec une note de (\d+(?:,\d+)?)", c)
        cnt = re.search(r"([\d\s\u202f\xa0]+) expériences vécues", c)
        img = re.search(r'<img[^>]+data-testid="image"[^>]+src="([^"]+)"', c) or re.search(r'src="(https://cf\.bstatic\.com/xdata/images/hotel/[^"]+)"', c)
        total = NUM(html.unescape(price.group(1)))
        rows.append({"source": "Booking.com", "kind": "hotel", "name": html.unescape(name.group(1)), "currency": "EUR", "nights": nights, "price_total": total,
                     "price_night": round(total / nights, 2), "rating": round(NUM(rev.group(1)) / 2, 2) if rev else None,  # Booking scores are /10
                     "reviews": int(re.sub(r"\D", "", cnt.group(1))) if cnt else None, "stars": None,
                     "lat": (geo.get(link.group(1).rsplit("/", 1)[-1].split(".")[0]) or (None, None))[0] if link else None,
                     "lng": (geo.get(link.group(1).rsplit("/", 1)[-1].split(".")[0]) or (None, None))[1] if link else None,
                     "image": html.unescape(img.group(1)) if img else None, "taxes_included": "Taxes et frais compris" in c, "free_cancel": "Annulation gratuite" in c, "checkin": checkin, "checkout": checkout,
                     "link": (link.group(1) + f"?checkin={checkin}&checkout={checkout}&group_adults={adults}") if link else None})
    return rows


def search(city, checkin, checkout, adults=2):
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    url = (f"https://www.booking.com/searchresults.fr.html?ss={quote(city)}&checkin={checkin}&checkout={checkout}"
           f"&group_adults={adults}&no_rooms=1&group_children=0&selected_currency=EUR")
    page, _ = capture(url, wait=14, until=None)
    rows = parse(page, checkin, checkout, nights, adults)
    if not rows:
        if "AwsWafIntegration" in page[:20000] and len(page) < 40000:
            raise RuntimeError("BLOCKED: Booking.com showed its AWS WAF challenge and it was not passed; not bypassed")
        raise RuntimeError("Booking: page had no hotel cards (layout changed?)")
    return rows
