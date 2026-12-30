"""Deutsche Bahn (bahn.de): station ids from its own place API inside the page, then the results open from a link."""
import re, time, urllib.parse as U
MAXTRIPS = 9
from base import consent, fetch, minutes, norm, num, stamp

JS = """async q => { const r = await fetch('/web/api/reiseloesung/orte?suchbegriff='+encodeURIComponent(q)+'&typ=ALL&limit=8'); const t = await r.text();
  try { const j = JSON.parse(t); const s = j.find(x => x.type === 'ST') || j[0];   // first real STATION: the first hit can be a street ('Rue de Barcelone')
        return s ? {id: s.id, name: s.name} : null } catch (e) { return {html: r.status + ' ' + t.slice(0, 60)} } }"""


def place(page, q):
    """Station id + name from DB's place API. A non-JSON answer is a block/error page: retry twice, then say so (never worked around)."""
    for i, wait in enumerate((8, 25, 60)):  # Akamai's denial is intermittent per IP and moment: back off further each time instead of asking again at once
        r = page.evaluate(JS, q)
        if not r or "html" not in r:
            return r
        print("DB place", q, "answered", r["html"], flush=True)
        if i < 2:
            time.sleep(wait)
    raise RuntimeError("BLOCKED: DB's place API answered an HTML block page three times (" + r["html"][:40] + ")")


def fare(body):
    """Cheapest FARE on a trip's offer page. Only offer prices count: the '2. Klasse, 78,99 €' summary lines (else a price standing alone on its line).
    Amounts inside sentences are fees ('Vor erstem Reisetag für 10,00 € stornierbar' once gave a 10 EUR train)."""
    offers = [num(x) for x in re.findall(r"2\. Klasse, (\d+,\d\d)\s*€", body)] or [num(x) for x in re.findall(r"(?m)^\s*(\d+,\d\d)\s*€\s*$", body)]
    offers = [x for x in offers if x and x > 0]
    return min(offers) if offers else None


def search(origin, dest, date, shard=0, shards=1):  # a shard opens only every shards-th trip, so several machines share one day
    box = {}

    def act(page):
        time.sleep(6); consent(page, ("Alle Cookies erlauben", "Allow all cookies", "Alle akzeptieren", "Alles akzeptieren", "Accept all", "Tout accepter")); time.sleep(2)
        a, b = place(page, origin), place(page, dest)
        if not a or not b:
            box["error"] = "DB: station not found"; return
        q = U.quote
        link = (f"https://www.bahn.de/buchung/fahrplan/suche#sts=true&so={q(a['name'])}&zo={q(b['name'])}&kl=2&r=13:16:KLASSENLOS:1&soid={q(a['id'], safe='')}&zoid={q(b['id'], safe='')}"
                f"&hd={date}T06:00:00&hza=D&ar=false&s=true&d=false&vm=00,01,02,03,04,05,06,07,08,09&fm=false&bp=false")
        box["link"] = link
        page.goto(link, wait_until="domcontentloaded"); time.sleep(20); consent(page, ("Alle Cookies erlauben", "Allow all cookies"))
        if "Fehler aufgetreten" in page.inner_text("body"):
            page.goto(link, wait_until="domcontentloaded"); time.sleep(10)
        time.sleep(15)
        try:
            page.get_by_text("Alter der Reisenden hinzufügen").first.click(timeout=5000); time.sleep(2)
            f = page.get_by_label(re.compile("Alter bei Reiseantritt"))
            f.first.click(timeout=3000); page.keyboard.type("30", delay=100); time.sleep(1)
            page.get_by_role("button", name="Übernehmen").first.click(timeout=4000); time.sleep(20)
        except Exception as ex: print("DB age ERR", str(ex)[:150], flush=True)
        page.screenshot(path="res_bahn_age.png")
        box["list"] = page.inner_text("body"); box["prices"] = []
        n = min(page.locator("button:has-text('Weiter')").count(), MAXTRIPS)
        for i in range(n):
            if i % shards != shard:
                box["prices"].append(None); continue
            try:
                page.locator("button:has-text('Weiter')").nth(i).click(timeout=6000); time.sleep(9)
                body = page.inner_text("body")
                price = fare(body)
                if price is None or price < 20:
                    box.setdefault("detail", []).append(body[:3500])  # no price or a suspiciously low one: keep the page so the rule can be checked
                box["prices"].append(price)
                page.go_back(wait_until="domcontentloaded"); time.sleep(9)
                if not page.locator("button:has-text('Weiter')").count():
                    time.sleep(8)
            except Exception as ex:
                box["prices"].append(None); print("DB trip", i, "ERR", str(ex)[:100], flush=True); break
        time.sleep(10)
        box["text"] = box["list"]

    fetch("https://www.bahn.de/", act)
    if "error" in box:
        raise LookupError(box["error"])
    return parse(box["text"], date, box["link"], box.get("prices", [])), "URL " + box["link"] + "\nPRICES " + str(box.get("prices")) + "\n" + box["text"] + "\nDETAIL " + "\n--DETAIL--\n".join(box.get("detail", []))


CARD = re.compile(r"(\d\d:\d\d) \| – \| (\d\d:\d\d) \| Dauer: \| [^|]*\| (\d+h(?: \d+min)?)(.*?)(?=\d\d:\d\d \| – \| \d\d:\d\d \| Dauer|Spätere Verbindungen|$)", re.S)


def parse(text, date, link, prices=()):
    rows = []
    for i, m in enumerate(CARD.finditer(norm(text))):
        dep, arr, dur, rest = m.groups()
        price = prices[i] if i < len(prices) else None
        if price is None:
            continue
        ch = re.search(r"(\d+) Umstieg", rest)
        mins = minutes(dur.replace("h", " h").replace("min", " min"))
        t = re.search(r"\| ((?:TGV|ICE|IC|EC|TER|RJ|NJ|Ouigo|OUIGO)[A-Za-z]* ?\d*) \|", rest)
        rows.append({"source": "DB", "mode": "train", "depart": stamp(date, dep), "arrive": stamp(date, dep, mins), "minutes": mins,
                     "price": price, "changes": int(ch.group(1)) if ch else 0, "label": "DB " + (t.group(1) if t else ""), "link": link,
                     "from": (re.search(r"Von: ([^|]+?) \|", rest) or [None, ""])[1].strip(), "to": (re.search(r"Nach: ([^|]+?) \|", rest) or [None, ""])[1].strip()})
    return rows
