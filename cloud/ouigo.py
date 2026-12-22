"""Ouigo: stations and date picked in the home form (the calendar shows the lowest price per day), then the results page text."""
import datetime, re, time
from base import consent, fetch, norm, stamp


def pick(page, name):
    """Prefer the 'toutes gares' entry (all stations of the city). A city with a single station has no such entry, only one radio row
    ('Marseille Saint-Charles') right under the typed text: click the match that sits just below the focused input, because a plain
    text match lands on the homepage's destination carousel instead."""
    try:
        page.get_by_text(re.compile(rf"^{re.escape(name)}.*toutes gares", re.I)).first.click(timeout=4000); time.sleep(2); return
    except Exception:
        pass
    box = page.locator("input:focus").first.bounding_box(timeout=3000)
    cands = page.get_by_text(re.compile(rf"^{re.escape(name)}", re.I))
    for i in range(min(cands.count(), 15)):
        bb = cands.nth(i).bounding_box()
        if bb and box and 0 < bb["y"] - box["y"] < box["height"] * 6 and abs(bb["x"] - box["x"]) < box["width"]:
            cands.nth(i).click(timeout=4000); time.sleep(2); return
    raise LookupError(f"Ouigo: station '{name}' not found in its form (Ouigo only serves France and Spain)")


def search(origin, dest, date):
    d = datetime.date.fromisoformat(date)
    box = {}

    def act(page):
        time.sleep(6); consent(page); time.sleep(2)
        page.get_by_text("Gare, ville").first.click(force=True, timeout=4000); time.sleep(1.5)
        page.keyboard.type(origin, delay=130); time.sleep(3)
        pick(page, origin); page.keyboard.type(dest, delay=130); time.sleep(3); pick(page, dest)
        page.get_by_text(re.compile(r"\d\d/\d\d/\d{4}")).first.click(timeout=4000); time.sleep(3)
        for _ in range(12):
            if page.get_by_text(re.compile(rf"{['Janvier','Février','Mars','Avril','Mai','Juin','Juillet','Août','Septembre','Octobre','Novembre','Décembre'][d.month-1]} {d.year}", re.I)).count():
                break
            page.locator("button:has(svg)").filter(has_text="").last.click(timeout=2000); time.sleep(0.6)
        box["cal"] = norm(page.inner_text("body"))
        mn = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"][d.month - 1]
        hb = page.get_by_text(re.compile(rf"^{mn} {d.year}$", re.I)).first.bounding_box()
        cands = page.get_by_text(str(d.day), exact=True)
        best, bd = None, 1e9
        for i in range(cands.count()):
            bb = cands.nth(i).bounding_box()
            if bb and bb["y"] > hb["y"] and abs((bb["x"] + bb["width"] / 2) - (hb["x"] + hb["width"] / 2)) < 420:
                dist = abs((bb["x"] + bb["width"] / 2) - (hb["x"] + hb["width"] / 2))
                if dist < bd: best, bd = cands.nth(i), dist
        if best is None:
            raise LookupError(f"Ouigo: day {d.day} not found in the calendar ({mn} {d.year}); probably no sale that far ahead")
        best.click(timeout=4000); time.sleep(1)
        page.get_by_text("Valider ma date").first.click(timeout=4000); time.sleep(2)
        page.screenshot(path="res_ouigo_form.png")
        page.get_by_role("button", name=re.compile("Rechercher", re.I)).first.click(timeout=5000); time.sleep(35)
        box["link"] = page.url; box["text"] = page.inner_text("body"); page.screenshot(path="res_ouigo_results.png")

    fetch("https://www.ouigo.com/", act)
    return parse(box.get("text", ""), date, box.get("link", "")), "URL " + box.get("link", "") + "\nCAL " + box.get("cal", "")[:1500] + "\n" + box.get("text", "")


CARD = re.compile(r"(\d\d:\d\d) \| ([^|]+?) \| (\d\d:\d\d) \| ([^|]+?) \| (\d+(?:,\d+)?) ?€ \| (\d+)h(\d\d)")


def parse(text, date, link):
    rows, seen = [], set()
    t = norm(text); t = t[t.find("Sélectionnez votre trajet"):]
    for m in CARD.finditer(t):
        dep, o, arr, dest, price, h, mi = m.groups()
        if (dep, o, arr, dest) in seen:
            continue
        seen.add((dep, o, arr, dest))
        mins = int(h) * 60 + int(mi)
        extra = "" if ("Gare de Lyon" in dest and "Part Dieu" in o) else f" ({o.split(' – ')[0].replace('Lyon ', '')} → {dest.split(' - ')[0].replace('Paris ', '')})"
        rows.append({"source": "Ouigo", "mode": "train", "depart": stamp(date, dep), "arrive": stamp(date, dep, mins), "minutes": mins,
                     "price": float(price.replace(",", ".")), "changes": 0, "label": "Ouigo" + extra, "link": link,
                     "from": o.strip(), "to": dest.strip()})
    return rows
