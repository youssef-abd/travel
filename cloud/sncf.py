"""SNCF Connect: home form (station dropdowns, date dialog with day buttons, hour box), then read the results page text."""
import datetime, re, time
from base import consent, fetch, minutes, norm, num, stamp

DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def _station(page, i, text):
    inp = page.locator("input:visible"); inp.nth(i).click(force=True); page.keyboard.type(text, delay=130); time.sleep(3)
    page.keyboard.press("Enter"); time.sleep(1.5)


def search(origin, dest, date):
    d = datetime.date.fromisoformat(date)
    label = f"{DAYS[d.weekday()]} {d.day:02d} {MONTHS[d.month - 1]} {d.year}"
    box = {}

    BLOCK = re.compile(r"Verification Required|unusual activity|temporarily restricted|Access is temporarily", re.I)

    def act(page):
        try:
            inner(page)
        except Exception:
            try:
                time.sleep(4)  # SNCF's block page ('Access is temporarily restricted') can replace the form a moment AFTER the click that timed out (seen twice 2026-12-30)
                if BLOCK.search(page.inner_text("body")[:1500]):
                    box["blocked"] = True; return  # the site's own block page: report it, never click through it
            except Exception:
                pass
            raise

    def inner(page):
        time.sleep(5)
        try: status = page.evaluate("() => performance.getEntriesByType('navigation')[0].responseStatus")  # the home page's own HTTP status (the page was already loaded when we got it)
        except Exception: status = 0
        if BLOCK.search(page.inner_text("body")[:1500]) or status in (403, 429):  # an HTTP 403/429 on the home page is the site's refusal too (seen 2026-12-30)
            box["blocked"] = True; return
        consent(page); time.sleep(1)
        page.locator('[role=tab]:has-text("Trains")').first.click(force=True); time.sleep(2)
        _station(page, 0, origin); _station(page, 1, dest)
        day = page.locator(f'button[aria-label="{label}"]')
        for _ in range(3):  # the day button exists in the page even while the calendar is closed (then it is hidden and inert): open the calendar until it is really visible
            if day.count() and day.first.is_visible():
                break
            page.locator("button[aria-label^='Aller']").first.click(force=True, timeout=4000); time.sleep(2)
        for _ in range(12):
            if day.count() and day.first.is_visible():
                break
            page.locator("button[aria-label='Afficher les mois suivants']").first.click(timeout=2000); time.sleep(0.6)
        day.first.click(timeout=4000); time.sleep(1)
        try:
            h = page.locator("input[value='10'], input[value='11'], input[value='12'], input[value='13'], input[value='14'], input[value='15'], input[value='16'], input[value='17'], input[value='18'], input[value='19'], input[value='20'], input[value='21'], input[value='22'], input[value='23']").first
            h.fill("5"); time.sleep(1)
        except Exception as ex: print("SNCF hour ERR", str(ex)[:100], flush=True)
        try: page.get_by_role("button", name=re.compile("Confirmer")).first.click(timeout=3000); time.sleep(1)
        except Exception: pass
        page.screenshot(path="res_sncf_form.png")
        page.get_by_role("button", name=re.compile("Rechercher", re.I)).last.click(force=True, timeout=8000)
        time.sleep(35)
        box["link"] = page.url; box["text"] = page.inner_text("body"); page.screenshot(path="res_sncf_results.png")

    for attempt in range(2):  # the station dropdown is flaky: one fast retry
        box.clear()
        try:
            fetch("https://www.sncf-connect.com/", act)
        except RuntimeError:
            if attempt:
                raise
            continue
        if box.get("blocked") or parse(box.get("text", ""), date, box.get("link", "")):
            break  # a block page is final: no second attempt
    if box.get("blocked"):
        raise LookupError("SNCF Connect blocked this cloud IP ('Access is temporarily restricted'). Not bypassed; its trains also come through Omio, Opodo and Rail Europe")
    return parse(box.get("text", ""), date, box.get("link", "")), "URL " + box.get("link", "") + "\n" + box.get("text", "")


CARD = re.compile(r"(?:\| |^)([^|]*?) Départ de [^|]*? à destination de [^|]*?\d\d:\d\d \| (\d\d:\d\d) \| ([^|]+?) \| (\d\d:\d\d) \| ([^|]+?) \| (\d+)h(\d\d) \| Durée : [^|]+ \| (Direct|\d+ correspondances?)(.*?)(?=\| [^|]*? Départ de |$)", re.S)


def parse(text, date, link):
    rows = []
    t = norm(text)
    for m in CARD.finditer(t[t.find("Liste des résultats"):]):
        op, dep, o, arr, dest, h, mi, ch, rest = m.groups()
        pm = re.search(r"Seconde classe \| (?:Dès \| )?(\d+(?:,\d+)?) €", rest)
        if not pm:
            continue
        n = re.search(r"(\d+) correspondance", ch)
        mins = int(h) * 60 + int(mi)
        rows.append({"source": "SNCF Connect", "mode": "train", "depart": stamp(date, dep), "arrive": stamp(date, dep, mins), "minutes": mins,
                     "price": float(pm.group(1).replace(",", ".")), "changes": int(n.group(1)) if n else 0, "label": "SNCF · " + op.strip().title().replace("Inoui", "INOUI"), "link": "https://www.sncf-connect.com/",
                     "from": o.strip(), "to": dest.strip()})
    return rows
