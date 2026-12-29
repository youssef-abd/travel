"""Can Vinted be read from a GitHub runner? 1) plain HTTP, 2) stealth browser page, 3) API called from inside the browser page."""
import json, time, traceback
import requests
from scrapling.fetchers import StealthyFetcher

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
API = "https://www.vinted.fr/api/v2/catalog/items?search_text=nike&per_page=5&order=newest_first"

# 1) plain HTTP
try:
    s = requests.Session(); s.headers["User-Agent"] = UA
    r = s.get("https://www.vinted.fr/", timeout=30)
    print("PLAIN home", r.status_code, r.headers.get("cf-mitigated"), flush=True)
    r = s.get(API, timeout=30, headers={"Accept": "application/json"})
    print("PLAIN api", r.status_code, r.text[:120].replace("\n", " "), flush=True)
except Exception as e: print("PLAIN ERR", str(e)[:200], flush=True)

# 2+3) stealth browser
def act(page):
    try:
        time.sleep(8)
        print("BROWSER title", page.title(), "| url", page.url, flush=True)
        body = page.inner_text("body")[:300].replace("\n", " ")
        print("BROWSER body", body, flush=True)
        for sel in ("#onetrust-accept-btn-handler", "button:has-text('Tout accepter')"):
            try: page.locator(sel).first.click(timeout=3000); break
            except Exception: pass
        time.sleep(3)
        res = page.evaluate("""async (u) => { const r = await fetch(u, {credentials:'include', headers:{'Accept':'application/json'}}); const t = await r.text(); return [r.status, t.slice(0,400)]; }""", API)
        print("IN-PAGE api", res[0], res[1][:300].replace("\n", " "), flush=True)
        try:
            d = json.loads(res[1] if len(res[1]) < 400 else "{}")
        except Exception: d = {}
        page.screenshot(path="res_vinted.png")
    except Exception: print("ACT ERR", traceback.format_exc()[-500:], flush=True)

try: StealthyFetcher.fetch("https://www.vinted.fr/", headless=False, solve_cloudflare=True, network_idle=False, timeout=120000, page_action=act)
except Exception as e: print("FETCH ERR", str(e)[:200], flush=True)
