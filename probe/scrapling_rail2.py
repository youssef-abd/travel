"""Rail Europe: read form action + hidden fields + station suggestion JSON, in-page."""
import time, json
from scrapling.fetchers import StealthyFetcher
def act(page):
    time.sleep(8)
    for t in ("Tout accepter", "Accepter", "Accept all"):
        try: page.get_by_role("button", name=t).first.click(timeout=1500); break
        except Exception: pass
    time.sleep(2)
    f = page.evaluate("""() => { const i = document.querySelector("input[name='search[start_station]']"); const fm = i && i.closest('form');
      return fm ? {action: fm.action, method: fm.method, fields: [...fm.elements].map(e => [e.name, e.type, (e.value||'').slice(0,60)])} : null }""")
    print("FORM", json.dumps(f, ensure_ascii=False)[:2500], flush=True)
    for q in ("lyon", "barcelon"):
        r = page.evaluate("async (q) => { const r = await fetch('/fr/whitelabel_station_suggestions?q='+q+'&limit=8&ignore_session=1'); return r.status + ' ' + (await r.text()).slice(0,1800) }", q)
        print("SUGG", q, r, flush=True)
try:
    StealthyFetcher.fetch("https://www.raileurope.com/fr", headless=False, solve_cloudflare=True, network_idle=False, timeout=180000, page_action=act)
except Exception as e: print("ERR", str(e)[:300])
