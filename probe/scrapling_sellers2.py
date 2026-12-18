import re, time, json
from scrapling.fetchers import StealthyFetcher
def common(page, net):
    page.on("response", lambda r: net.append((r.request.method, r.status, r.url[:230])) if r.request.resource_type in ("xhr", "fetch", "document") and not re.search(r"google|doubleclick|facebook|trustpilot|cookie|consent|datadome|criteo|bing|hotjar|segment|sentry|quantum|cdn-cgi|clarity|didomi|customer\.io|appspot|analytics", r.url) else None)
    time.sleep(8)
    for t in ("Tout accepter", "Accepter", "Accept all", "Accept", "Agree", "OK"):
        try: page.get_by_role("button", name=t).first.click(timeout=1500); break
        except Exception: pass
    time.sleep(2)
def odigeo(name, url):
    net = []
    def act(page):
        common(page, net)
        r = page.evaluate("async () => { const r = await fetch('/frontend-home/service/geo/itinerary/autocomplete;searchWord=lyon;departureOrArrival=DEPARTURE;addSearchByCountry=true;addSearchByRegion=true;product=TRAIN'); return r.status+' '+(await r.text()).slice(0,1500) }")
        print(name, "AUTOC", r, flush=True)
        def pick(ph, txt):
            e = page.locator(f"input[placeholder^=\"{ph}\"]").first
            e.click(force=True, timeout=5000); e.press_sequentially(txt, delay=140); time.sleep(3.5)
            page.keyboard.press("ArrowDown"); page.keyboard.press("Enter"); time.sleep(1.5)
        try:
            pick("D'où", "Lyon"); pick("Où allez", "Barcelone")
            page.screenshot(path=f"res_{name}2.png")
            page.locator("input[placeholder^='Départ le']").first.click(force=True, timeout=4000); time.sleep(2)
            page.screenshot(path=f"res_{name}3.png")
            print(name, "CAL", page.inner_text("body")[:700].replace("\n", " | "), flush=True)
        except Exception as ex: print(name, "flow ERR", str(ex)[:200], flush=True)
    try: StealthyFetcher.fetch(url, headless=False, solve_cloudflare=True, network_idle=False, timeout=170000, page_action=act)
    except Exception as e: print(name, "ERR", str(e)[:200], flush=True)
    for x in net[:20]: print(name, "NET", x, flush=True)
def sleeper():
    net = []
    def act(page):
        common(page, net)
        try:
            page.get_by_text("Choose a station").first.click(timeout=4000); time.sleep(2); page.screenshot(path="res_sleeper2.png")
            print("sleeper STATIONS", page.inner_text("body")[:900].replace("\n", " | "), flush=True)
        except Exception as ex: print("sleeper ERR", str(ex)[:200], flush=True)
    try: StealthyFetcher.fetch("https://booking.europeansleeper.eu/en", headless=False, solve_cloudflare=True, network_idle=False, timeout=170000, page_action=act)
    except Exception as e: print("sleeper ERR", str(e)[:200], flush=True)
    for x in net[:20]: print("sleeper NET", x, flush=True)
odigeo("opodo", "https://www.opodo.fr/trains/"); sleeper()
