"""Opodo, Go Voyages, European Sleeper: find the search form, type an origin, log XHRs + screenshots."""
import re, time, json, sys
from scrapling.fetchers import StealthyFetcher
SITES = {"opodo": "https://www.opodo.fr/trains/", "govoyages": "https://www.govoyages.com/trains/", "sleeper": "https://booking.europeansleeper.eu/en"}
for name, url in SITES.items():
    net = []
    def act(page, n=name):
        page.on("response", lambda r: net.append((r.request.method, r.status, r.url[:150])) if r.request.resource_type in ("xhr", "fetch") and not re.search(r"google|doubleclick|facebook|trustpilot|cookie|consent|datadome|criteo|bing|hotjar|segment|sentry|quantum|cdn-cgi", r.url) else None)
        time.sleep(8)
        for t in ("Tout accepter", "Accepter", "Accept all", "Accept", "Agree", "OK"):
            try: page.get_by_role("button", name=t).first.click(timeout=1500); break
            except Exception: pass
        time.sleep(2)
        try: page.keyboard.press("Escape")
        except Exception: pass
        print(n, "INPUTS", page.evaluate("[...document.querySelectorAll('input,[role=combobox]')].filter(i=>i.offsetParent).map(i=>[i.tagName,i.name,i.id,i.placeholder,i.type,i.getAttribute('aria-label')]).slice(0,14)"), flush=True)
        page.screenshot(path=f"res_{n}0.png")
        try:
            e = page.locator("input:visible").first
            e.click(force=True, timeout=5000); e.press_sequentially("Lyon", delay=150); time.sleep(5)
            page.screenshot(path=f"res_{n}1.png")
            print(n, "AFTER TYPING", page.inner_text("body")[:500].replace("\n", " | "), flush=True)
        except Exception as ex: print(n, "type ERR", str(ex)[:150], flush=True)
    try:
        p = StealthyFetcher.fetch(url, headless=False, solve_cloudflare=True, network_idle=False, timeout=150000, page_action=act)
        print(name, "status", p.status, flush=True)
    except Exception as e: print(name, "ERR", str(e)[:200], flush=True)
    for x in net[:15]: print(name, "NET", x, flush=True)
