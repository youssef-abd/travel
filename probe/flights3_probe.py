"""Probe 3 for flight sites (one site per matrix job): open a deep link, print the page text prices and the biggest JSON calls. Never clicks a challenge."""
import json, re, sys, time
site = sys.argv[1]
D = "2027-02-12"
URLS = {
 "aviasales": "https://www.aviasales.com/search/LYS1202BCN1?currency=eur",
 "tripcom": "https://fr.trip.com/flights/lyon-to-barcelona/tickets-lys-bcn?dcity=lys&acity=bcn&ddate=2027-02-12&triptype=ow&class=y&quantity=1&locale=fr-FR&curr=EUR",
 "booking": "https://flights.booking.com/flights/LYS.AIRPORT-BCN.AIRPORT/?type=ONEWAY&adults=1&cabinClass=ECONOMY&children=&from=LYS.AIRPORT&to=BCN.AIRPORT&depart=2027-02-12&sort=BEST&travelPurpose=leisure&locale=fr&currency=EUR",
 "wizzair": "https://wizzair.com/fr-fr/booking/select-flight/LYS/BCN/2027-02-12/null/1/0/0/null",
 "jetcost": "https://www.jetcost.fr/vols/LYS-BCN/2027-02-12",
 "liligo": "https://www.liligo.fr/vols/LYS-BCN/2027-02-12",
 "momondo": "https://www.momondo.fr/flight-search/LYS-BCN/2027-02-12?sort=bestflight_a",
 "lastminute": "https://www.fr.lastminute.com/vols/LYS-BCN/2027-02-12",
}
PRICE = re.compile(r"(\d{2,4}(?:[.,]\d\d)?\s?€|€\s?\d{2,4}(?:[.,]\d\d)?)")
from scrapling.fetchers import StealthyFetcher
calls = []
def act(page):
    def on(r):
        if r.request.resource_type in ("xhr", "fetch"):
            try: b = r.text()
            except Exception: b = ""
            calls.append({"u": r.url, "s": r.status, "m": r.request.method, "n": len(b), "b": b[:400000]})
    page.on("response", on)
    time.sleep(12)
    for t in ("Tout accepter", "Accepter", "Accept all", "Accept", "Accepter et fermer", "J'accepte", "OK", "Accepter tout"):
        try: page.get_by_text(t, exact=True).first.click(timeout=1200); print(site, "consent", t, flush=True); break
        except Exception: pass
    time.sleep(40)
    print(site, "URL", page.url[:200], "TITLE", page.title()[:80], flush=True)
    txt = page.inner_text("body"); print(site, "TEXT", re.sub(r"\s+", " ", txt)[:700], flush=True)
    print(site, "PRICES", PRICE.findall(txt)[:12], flush=True)
    page.screenshot(path=f"res_{site}.png")
try: StealthyFetcher.fetch(URLS[site], headless=False, solve_cloudflare=False, network_idle=False, timeout=160000, page_action=act)
except Exception as e: print(site, "ERR", str(e)[:250], flush=True)
big = sorted([c for c in calls if c["n"] > 3000], key=lambda c: -c["n"])[:8]
for c in big:
    print(site, "BIG", c["m"], c["s"], c["n"], c["u"][:180], flush=True)
for i, c in enumerate(big[:4]): open(f"res_{site}_big{i}.json", "w", encoding="utf-8").write(json.dumps(c, ensure_ascii=False))
