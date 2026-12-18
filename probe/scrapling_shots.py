"""Cloud look at train-seller sites: status, challenge words, screenshot of the page."""
import re, time
from scrapling.fetchers import StealthyFetcher

SITES = {"opodo": "https://www.opodo.fr/trains/", "govoyages": "https://www.govoyages.com/trains/",
         "raileurope": "https://www.raileurope.com/fr", "sleeper": "https://booking.europeansleeper.eu/en"}
for name, url in SITES.items():
    def act(page, n=name):
        time.sleep(8)
        for t in ("Tout accepter", "Accepter", "Accept all", "Agree", "OK"):
            try:
                page.get_by_role("button", name=t).first.click(timeout=1500); break
            except Exception:
                pass
        time.sleep(3)
        try: page.screenshot(path=f"res_{n}.png", timeout=10000)
        except Exception: pass
    try:
        p = StealthyFetcher.fetch(url, headless=False, solve_cloudflare=True, network_idle=False, timeout=120000, page_action=act)
        text = p.get_all_text()
        ch = re.findall(r"just a moment|captcha|datadome|access denied|restreint|robot", text[:3000], re.I)
        print(f"{name:10} status={p.status} title={(p.css('title::text').get() or '')[:60]!r} len={len(text)} challenge={ch[:3]}", flush=True)
    except Exception as e:
        print(f"{name:10} ERR {str(e)[:150]}", flush=True)
