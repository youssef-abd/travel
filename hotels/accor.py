"""Accor (all.accor.com: Ibis, Novotel, Mercure, Sofitel, MGallery...): only Accor-group hotels (72 in Lyon). The search page is opened from a direct link and its own call
POST api.accor.com/bff/v1/graphql ('BestOffers', 20 hotels per page, more as the page scrolls) is read; replaying that call over plain HTTP gives 401 (needs the page's session), so browser only.
Price = whole stay, taxes and fees included. The public price is the STANDARD rate; the cheaper MEMBER rate needs a free ALL membership, kept as `member_price_total`. No guest score on this site."""
import json
from datetime import date
from urllib.parse import quote
from browser import capture


def parse(bodies, checkin, checkout, nights, adults):
    rows, seen = [], set()
    for b in bodies:
        try:
            offers = json.loads(b)["data"]["bestOffers"]["bestOffers"]
        except Exception:
            continue
        for o in offers:
            h = o["hotel"]
            if h["id"] in seen or (o.get("availability") or {}).get("status") != "AVAILABLE":
                continue
            p = (o.get("offer") or {}).get("pricing") or {}
            pm, alt = p.get("main") or {}, p.get("alternative") or {}
            is_member = "MEMBER_RATE" in (pm.get("categories") or [])
            member = pm.get("amount") if is_member else None
            pub = alt.get("amount") if "STANDARD" in (alt.get("categories") or []) else (None if is_member else pm.get("amount"))
            total = pub or member
            if not total or p.get("aggregationType") != "TOTAL_STAY":
                continue
            seen.add(h["id"])
            stay = (o["offer"].get("lengthOfStay") or {}).get("value") or nights
            loc = (h.get("localization") or {}).get("address") or {}
            fm = (((h.get("medias") or {}).get("items") or [{}])[0].get("availableFormats")) or []
            img = next((f["url"] for f in fm if "346_260" in (f.get("url") or "")), None) or (fm[-1]["url"] if fm else None)
            gal = [u for u in (next((f["url"] for f in (it.get("availableFormats") or []) if "346_260" in (f.get("url") or "")), None) for it in ((h.get("medias") or {}).get("items") or [])[:4]) if u]
            rows.append({"source": "Accor", "kind": (h.get("lodging") or {}).get("label") or "hotel", "name": h["name"], "currency": p.get("currency", "EUR"), "nights": stay,
                         "price_total": round(total, 2), "price_night": round(total / stay, 2), "member_price_total": round(member, 2) if member and pub else None,
                         "brand": (h.get("brand") or {}).get("label"), "rating": None, "reviews": None, "stars": (h.get("rating") or {}).get("stars"),
                         "distance_m": (o.get("distance") or {}).get("meters"), "postcode": loc.get("zipCode"), "taxes_included": "inclus" in (p.get("formattedTaxType") or "").lower(),
                         "checkin": checkin, "checkout": checkout, "image": img, "images": gal or ([img] if img else []), "link": f"https://all.accor.com/hotel/{h['id']}/index.fr.shtml"})
    return rows


def search(city, checkin, checkout, adults=2, scrolls=4):
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    import place
    slug = quote(place.ascii_name(city.strip().lower()).replace(" ", "-"))
    url = (f"https://all.accor.com/booking/fr/accor/hotels/{slug}?compositions={adults}&stayplus=false&snu=false&hideWDR=false&accessibleRooms=false"
           f"&hideHotelDetails=false&dateIn={checkin}&nights={nights}&destination={slug}")
    _, hits = capture(url, match=("bff/v1/graphql",), wait=30, scrolls=scrolls, until=lambda h: any('"bestOffers"' in b[:200] and len(b) > 50000 for _, _, b in h))
    rows = parse([b for _, _, b in hits if '"bestOffers"' in b[:200]], checkin, checkout, nights, adults)
    if not rows:
        raise RuntimeError("Accor: no hotel offers came back (unknown destination slug, blocked or layout changed?)")
    return rows
