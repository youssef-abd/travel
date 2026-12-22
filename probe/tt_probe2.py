"""Probe 2: Tictactrip results page API calls; Trenitalia form + station autocomplete (typing only, no search)."""
import json, re, time
from scrapling.fetchers import StealthyFetcher

def hook(page, calls, skip=("google", "doubleclick", "pinterest", "axept", "sentry", "facebook", "tiktok", "criteo", "hotjar", "clarity")):
    def on_resp(r):
        if r.request.resource_type in ("xhr", "fetch", "document") and not any(s in r.url for s in skip):
            try: body = r.text()
            except Exception: body = ""
            calls.append({"url": r.url, "status": r.status, "method": r.request.method, "post": (r.request.post_data or "")[:600], "len": len(body), "body": body[:120000]})
    page.on("response", on_resp)

def tictac():
    calls = []
    def act(page):
        hook(page, calls); time.sleep(10)
        try: page.get_by_text("Tout accepter", exact=True).first.click(timeout=1500)
        except Exception: pass
        time.sleep(15)
        print("tt URL", page.url, flush=True)
        print("tt TEXT", page.inner_text("body")[:1500].replace("\n", " | "), flush=True)
        page.screenshot(path="res_tt2.png")
    try: StealthyFetcher.fetch("https://www.tictactrip.eu/search/lyon/paris", headless=False, solve_cloudflare=True, network_idle=False, timeout=150000, page_action=act)
    except Exception as e: print("tt ERR", str(e)[:250], flush=True)
    for i, c in enumerate(calls):
        print("tt CALL", i, c["method"], c["status"], c["len"], c["url"][:170], "POST", c["post"][:200], flush=True)
        open(f"res_tt2_c{i}.json", "w", encoding="utf-8").write(json.dumps(c, ensure_ascii=False))

def treni():
    calls = []
    def act(page):
        hook(page, calls); time.sleep(8)
        try: page.get_by_text("Tout accepter", exact=True).first.click(timeout=1500)
        except Exception: pass
        time.sleep(2)
        forms = page.evaluate("() => [...document.forms].map(f => ({id: f.id, action: f.action, method: f.method, fields: [...f.elements].map(e => [e.name, e.id, e.type, (e.value||'').slice(0,40)]).slice(0,40)}))")
        print("tn FORMS", json.dumps(forms, ensure_ascii=False)[:3500], flush=True)
        for name in ("Lyon", "Paris"):
            try:
                box = page.locator("#departureStationText" if name == "Lyon" else "#arrivalStationText")
                box.click(timeout=4000); time.sleep(0.8); page.keyboard.type(name, delay=450); time.sleep(4)
                print("tn SUGG", name, page.evaluate("() => [...document.querySelectorAll('[role=option],li,.autocomplete-item,.suggestion')].map(e => e.innerText.trim()).filter(t => t && t.length < 60).slice(0,15)"), flush=True)
                page.screenshot(path=f"res_tn_{name}.png")
            except Exception as e: print("tn TYPE ERR", name, str(e)[:200], flush=True)
        print("tn DONE", page.evaluate("() => ({d: document.getElementById('departureStationInput')?.value, a: document.getElementById('arrivalStationInput')?.value})"), flush=True)
    try: StealthyFetcher.fetch("https://trenitalia.fr/", headless=False, solve_cloudflare=True, network_idle=False, timeout=150000, page_action=act)
    except Exception as e: print("tn ERR", str(e)[:250], flush=True)
    for i, c in enumerate(calls):
        print("tn CALL", i, c["method"], c["status"], c["len"], c["url"][:170], "POST", c["post"][:200], flush=True)
        open(f"res_tn2_c{i}.json", "w", encoding="utf-8").write(json.dumps(c, ensure_ascii=False))

tictac(); treni()
