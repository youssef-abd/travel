"""Deutsche Bahn (bahn.de): station ids from its own place API inside the page, then the results open from a link."""
import time, urllib.parse as U
from base import consent, fetch, norm

JS = """async q => { const r = await fetch('/web/api/reiseloesung/orte?suchbegriff='+encodeURIComponent(q)+'&typ=ALL&limit=5'); const j = await r.json(); return j[0] ? {id: j[0].id, name: j[0].name} : null }"""


def search(origin, dest, date):
    box = {}

    def act(page):
        time.sleep(6); consent(page, ("Alle akzeptieren", "Alles akzeptieren", "Accept all", "Tout accepter")); time.sleep(2)
        a, b = page.evaluate(JS, origin), page.evaluate(JS, dest)
        if not a or not b:
            box["error"] = "DB: station not found"; return
        q = U.quote
        link = (f"https://www.bahn.de/buchung/fahrplan/suche#sts=true&so={q(a['name'])}&zo={q(b['name'])}&kl=2&r=13:16:KLASSENLOS:1&soid={q(a['id'], safe='')}&zoid={q(b['id'], safe='')}"
                f"&hd={date}T06:00:00&hza=D&ar=false&s=true&d=false&vm=00,01,02,03,04,05,06,07,08,09&fm=false&bp=false")
        box["link"] = link
        page.goto(link, wait_until="domcontentloaded"); time.sleep(35)
        box["text"] = page.inner_text("body")

    fetch("https://www.bahn.de/", act)
    if "error" in box:
        raise LookupError(box["error"])
    return parse(box["text"], date, box["link"]), "URL " + box["link"] + "\n" + box["text"]


def parse(text, date, link):
    return []
