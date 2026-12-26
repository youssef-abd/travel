"""Abritel (Vrbo France, Expedia Group): vacation rentals + apart-hotels. Plain HTTP gets HTTP 429, the stealth browser gets the page, whose result cards are server-rendered
(14 per load: whole-stay price after discount, 'N par nuit', taxes and fees included, rating /10, review count). The Expedia-group markup (data-stid="lodging-card-responsive")
is the same on Hotels.com and Expedia, untested here. No listing link in the card, so the link is the search page."""
import html, re
from datetime import date
from urllib.parse import quote
from browser import capture

clean = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "|", re.sub(r"<(script|style)[^>]*>.*?</\1>", "", s, flags=re.S)))).replace("\xa0", " ").replace("\u202f", " ")
num = lambda s: float(re.sub(r"[^\d,.]", "", s).replace(",", "."))
KINDS = r"(Appart’hôtel|Appartement|Maison|Studio|Chambre|Hôtel|Villa|Péniche|Loft|Chalet|Résidence|Auberge|Bateau|Cabane|Gîte)"


def parse(page, checkin, checkout, nights, adults, link):
    rows, seen = [], set()
    chunks = page.split('data-stid="lodging-card-responsive"')[1:]
    for raw in chunks:
        raw = raw[:16000]
        x = clean(raw)
        names = [n for n in re.findall(r"<h3[^>]*>([^<]+)</h3>", raw) if not n.startswith("Galerie photos")]
        name = html.unescape(names[0]).strip() if names else None
        pr = re.search(r"Le prix actuel est de ([\d ]+) €", x) or re.search(r"Le prix est de ([\d ]+) €", x)
        if not name or not pr or name in seen:
            continue
        seen.add(name)
        stay = re.search(r"pour (\d+) nuits?", x); pn = re.search(r"([\d ]+) € par nuit", x)
        total = num(pr.group(1).replace(" ", "")); n = int(stay.group(1)) if stay else nights
        rt = re.search(r"([\d,]+) sur 10", x); rc = re.search(r"\(([\d ]+) avis\)", x); kind = re.search(r"\|\|\|\|" + KINDS + r"\|", x)
        rows.append({"source": "Abritel", "kind": kind.group(1) if kind else "rental", "name": name, "currency": "EUR", "nights": n, "price_total": total,
                     "price_night": num(pn.group(1).replace(" ", "")) if pn else round(total / n, 2), "rating": round(num(rt.group(1)) / 2, 2) if rt else None,  # /10
                     "reviews": int(rc.group(1).replace(" ", "")) if rc else None, "stars": None, "taxes_included": True if "taxes et frais compris" in x else None,  # None = the card does not say
                     "free_cancel": "Entièrement remboursable" in x, "checkin": checkin, "checkout": checkout, "link": link})
    return rows


def search(city, checkin, checkout, adults=2):
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    url = f"https://www.abritel.fr/search?destination={quote(city)}&startDate={checkin}&endDate={checkout}&adults={adults}"
    page, _ = capture(url, wait=22)
    rows = parse(page, checkin, checkout, nights, adults, url)
    if not rows:
        raise RuntimeError("Abritel: no result cards (blocked or layout changed?)")
    return rows
