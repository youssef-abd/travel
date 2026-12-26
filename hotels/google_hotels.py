"""Google Hotels (aggregates Booking, Expedia, the hotels' own sites...): plain HTTP, no browser, same trick as cloud/googleflights.py.
The query text carries the dates ('hotels Lyon 2027-02-10 to 2027-02-12'; the ts= parameter is ignored by Google). The first page holds ~20 hotels,
each card has the cheapest offer ('Prix a partir de 69 EUR', tooltip 'Prix total de 138 EUR / 2 nuits (taxes et frais compris)')."""
import html, re
from urllib.parse import quote

COOKIE = "SOCS=CAESEwgDEgk0ODE3Nzk3MjQaAmVuIAEaBgiA_LyaBg; CONSENT=PENDING+987"  # the 'accept' choice of Google's consent page
NUM = lambda s: float(re.sub(r"[^\d,\.]", "", s.replace("\xa0", "").replace(" ", "")).replace(",", "."))


def parse(page, checkin, checkout, nights):
    rows, seen = [], set()
    for block in page.split('<a class="PVOOXe"')[1:]:
        name = re.search(r"<h2[^>]*>([^<]+)</h2>", block)
        if not name:
            continue
        name = html.unescape(name.group(1)).strip()
        lab = re.search(r'aria-label="Prix à partir de ([^"]+?),\s', block)
        if not lab or name in seen:
            continue
        seen.add(name)
        tot = re.search(r"Prix total de ([\d\s\xa0\u202f,\.]+)\s?€</div><div[^>]*>(\d+)\s?nuits?", block)
        total = NUM(tot.group(1)) if tot else None
        n = int(tot.group(2)) if tot else nights
        shown = NUM(html.unescape(lab.group(1)).split("€")[0])
        rating = re.search(r'aria-label="([\d,\.]+)\s+étoiles sur\s+5 d&#39;après ([\d\s\u202f]+)\s+avis', block)
        stars = re.search(r"tourisme (\d)\s+étoiles?", block)
        href = re.search(r'href="(/travel/hotels/entity/[^"?]+)', block)
        rows.append({"source": "Google Hotels", "kind": "hotel", "name": name, "currency": "EUR", "nights": n,
                     "price_total": total if total else round(shown * nights, 2), "price_night": round(total / n, 2) if total else shown,
                     "rating": NUM(rating.group(1)) if rating else None, "reviews": int(re.sub(r"\D", "", rating.group(2))) if rating else None,
                     "stars": int(stars.group(1)) if stars else None,
                     "checkin": checkin, "checkout": checkout, "link": "https://www.google.com" + href.group(1) if href else None})
    return rows


def search(city, checkin, checkout, adults=2):
    from datetime import date
    from curl_cffi import requests as C
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    q = f"hotels {city} {checkin} to {checkout}"
    r = C.get(f"https://www.google.com/travel/search?q={quote(q)}&hl=fr&curr=EUR", impersonate="chrome",
              headers={"cookie": COOKIE, "accept-language": "fr-FR,fr;q=0.9"}, timeout=40)
    if r.status_code != 200:
        raise RuntimeError(f"Google Hotels answered HTTP {r.status_code}")
    if "Before you continue" in r.text[:6000] or "Avant d'accéder" in r.text[:6000]:
        raise RuntimeError("BLOCKED: Google asks for cookie consent again (cookie no longer accepted)")
    if "<title>Verifying" in r.text[:3000] or "unusual traffic" in r.text[:6000]:
        raise RuntimeError("BLOCKED: Google shows its bot check to this IP; not bypassed")
    rows = parse(r.text, checkin, checkout, nights)
    if not rows:
        raise RuntimeError("Google Hotels page had no hotel cards (layout changed?)")
    return rows
