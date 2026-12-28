"""Expedia-group sites in the stealth browser: Abritel (Vrbo France), Hotels.com, Expedia. Same page engine, same markup: every result is a `data-stid="lodging-card-responsive"` block.
Plain HTTP = 429 on all three; the stealth browser gets the page, the cards are server-rendered and one scroll lazy-loads up to ~100 of them. Price = whole stay after discount, taxes and fees
included when the card says so; rating /10 (-> /5), review count, stars ('Catégorie d'hébergement : N'), free cancellation. Expedia cards carry a hotel link, the others link to the search.
Cloud (GitHub runner, 2026-12-27): Expedia loads, Hotels.com = 429, Abritel mostly 429. Each card is read WHOLE (cutting it at 16,000 characters lost the price of half the hotels)."""
import html, re, time
from datetime import date
from urllib.parse import quote

from browser import capture

SITES = {
    "abritel": {"label": "Abritel", "search": "https://www.abritel.fr/search", "host": "https://www.abritel.fr"},
    "hotelscom": {"label": "Hotels.com", "search": "https://fr.hotels.com/Hotel-Search", "host": "https://fr.hotels.com"},
    "expedia": {"label": "Expedia", "search": "https://www.expedia.fr/Hotel-Search", "host": "https://www.expedia.fr"},
}
clean = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "|", re.sub(r"<(script|style)[^>]*>.*?</\1>", "", s, flags=re.S)))).replace("\xa0", " ").replace("\u202f", " ")
num = lambda s: float(re.sub(r"[^\d,.]", "", s).replace(",", "."))
KINDS = r"(Appart’hôtel|Appartement|Maison|Studio|Chambre|Hôtel|Villa|Péniche|Loft|Chalet|Résidence|Auberge|Bateau|Cabane|Gîte)"


def parse(page, site, checkin, checkout, nights, search_url):
    s = SITES[site]
    rows, seen = [], set()
    for raw in page.split('data-stid="lodging-card-responsive"')[1:]:
        raw = raw[:90000]  # one card is ~20-25 kB; the last chunk also holds the page footer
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
        st = re.search(r"Catégorie d.hébergement : (\d)", x)
        href = re.search(r'href="(/[^"]*\.h\d+\.Description-Hotel[^"]*)"', raw)
        gal = []  # only ~1 card in 4 has loaded its photos yet
        for u in re.findall(r'src="(https://images\.trvl-media\.com/lodging/[^"]+)"', raw):
            u = re.sub(r"rw=\d+&rh=\d+", "rw=400&rh=300", html.unescape(u))
            if u not in gal:
                gal.append(u)
        gal = gal[:4]; img = gal[0] if gal else None
        # kind default: Abritel is a rental site; Expedia and Hotels.com list hotels unless the card names another type
        rows.append({"source": s["label"], "kind": kind.group(1) if kind else ("rental" if site == "abritel" else "hotel"), "name": name, "currency": "EUR", "nights": n, "price_total": total,
                     "price_night": num(pn.group(1).replace(" ", "")) if pn else round(total / n, 2), "rating": round(num(rt.group(1)) / 2, 2) if rt else None,
                     "reviews": int(rc.group(1).replace(" ", "")) if rc else None, "stars": int(st.group(1)) if st else None,
                     "taxes_included": True if "taxes et frais compris" in x else None,  # None = the card does not say
                     "free_cancel": "Entièrement remboursable" in x, "checkin": checkin, "checkout": checkout, "image": img, "images": gal,
                     "link": s["host"] + html.unescape(href.group(1)) if href else search_url})
    return rows


def _scroll(page, hits):
    card = '[data-stid="lodging-card-responsive"]'
    last = 0
    for _ in range(5):  # one long scroll lazy-loads the list (8 -> 100 cards on Expedia); repeat until the count stops growing
        page.mouse.wheel(0, 6000); time.sleep(4)
        n = page.locator(card).count()
        if n == last:
            break
        last = n


def search_site(site, city, checkin, checkout, adults=2):
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    if nights < 1:
        raise ValueError("checkout must be after checkin")
    s = SITES[site]
    url = f"{s['search']}?destination={quote(city)}&startDate={checkin}&endDate={checkout}&adults={adults}&rooms=1&sort=RECOMMENDED"
    page, _ = capture(url, wait=15, after=_scroll)
    title = (re.findall(r"<title>(.*?)</title>", page) or [""])[0]
    import place
    from merge import tokens
    want = {" ".join(tokens(city, set())), " ".join(tokens(place.resolve(city)["name_en"], set()))}
    if title and not any(w and w.split()[0] in " ".join(tokens(title, set())) for w in want):
        raise RuntimeError(f"{s['label']}: the search was for '{title}', not '{city}'")
    rows = parse(page, site, checkin, checkout, nights, url)
    if not rows:
        raise RuntimeError(f"{s['label']}: no result cards (blocked or layout changed?)")
    return rows
