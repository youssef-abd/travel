"""Capture full page text + the big itinerary JSON of one flight site (generic test route), to write a parser offline."""
import json, sys, time
from scrapling.fetchers import StealthyFetcher
site = sys.argv[1]
URL = {"edreams": "https://www.edreams.fr/travel/#results/type=R;dep=2027-02-12;from=LYS;to=BCN;ret=2027-02-16;collectionmethod=false;airlinescodes=false;internalSearch=true",
       "skyscanner": "https://www.skyscanner.fr/transport/vols/lys/bcn/270212/270216/?adultsv2=1&currency=EUR"}[site]
big = []
def act(page):
    page.set_default_timeout(20000)
    def on(r):
        try:
            if "json" in (r.headers.get("content-type") or "") and r.status == 200 and ("graphql" in r.url or "unified-search" in r.url):
                b = r.text()
                if len(b) > 100000: big.append((r.url, b))
        except Exception: pass
    page.on("response", on)
    time.sleep(14)
    for lab in ("Tout accepter", "Accepter", "Accept all", "J'accepte", "OK"):
        try: page.get_by_text(lab, exact=True).first.click(timeout=1500); break
        except Exception: pass
    time.sleep(45)
    open(f"cap_{site}.txt", "w", encoding="utf-8").write(page.inner_text("body"))
    page.screenshot(path=f"cap_{site}.png", timeout=8000)
StealthyFetcher.fetch(URL, headless=False, solve_cloudflare=True, network_idle=False, timeout=150000, page_action=act)
print(len(big), [len(b) for u, b in big])
if big:
    u, b = max(big, key=lambda x: len(x[1]))   # the fullest answer
    open(f"cap_{site}.json", "w", encoding="utf-8").write(b)
