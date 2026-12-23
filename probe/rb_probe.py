"""Diagnose Rail Europe and DB failures: what do the in-page API calls answer from the runner? Prints status, type, first bytes. Never clicks a challenge."""
import re, sys, time
sys.path.insert(0, "cloud")
from base import consent, fetch

site, city = sys.argv[1], sys.argv[2]
URL = {"rail": "https://www.raileurope.com/fr", "db": "https://www.bahn.de/"}[site]
Q = {"rail": "/fr/whitelabel_station_suggestions?q=%s&limit=3&ignore_session=1", "db": "/web/api/reiseloesung/orte?suchbegriff=%s&typ=ALL&limit=5"}[site]
JS = """async u => { const r = await fetch(u); const t = await r.text(); return [r.status, r.headers.get('content-type'), t.length, t.slice(0, 500)] }"""

def act(page):
    time.sleep(8)
    print(site, "URL", page.url, "TITLE", page.title()[:80], flush=True)
    print(site, "TEXT", re.sub(r"\s+", " ", page.inner_text("body"))[:300], flush=True)
    consent(page, ("Tout accepter", "Accepter", "Accept all", "Alle Cookies erlauben", "Allow all cookies"))
    time.sleep(3)
    for q in (city, "Lyon", city):
        try: print(site, "CALL", q, page.evaluate(JS, Q % q), flush=True)
        except Exception as e: print(site, "CALLERR", q, str(e)[:200], flush=True)
        time.sleep(2)
    print(site, "FORM", page.locator("input[name='search[start_station]']").count(), flush=True)
    page.screenshot(path=f"res_{site}.png")

fetch(URL, act)
