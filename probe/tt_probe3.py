"""Probe 3: Tictactrip real search call (click 'Trouver mes billets'); Trenitalia form submit with hidden station ids."""
import json, time
from scrapling.fetchers import StealthyFetcher
SKIP = ("google", "doubleclick", "pinterest", "axept", "sentry", "facebook", "tiktok", "criteo", "hotjar", "clarity", "bing", "linkedin", "snap")

def hook(page, calls):
    def on_resp(r):
        if r.request.resource_type in ("xhr", "fetch", "document") and not any(s in r.url for s in SKIP):
            try: body = r.text()
            except Exception: body = ""
            calls.append({"url": r.url, "status": r.status, "method": r.request.method, "post": (r.request.post_data or "")[:800], "hdr": {k: v[:80] for k, v in r.request.headers.items() if k.lower() in ("authorization", "x-api-key", "content-type", "x-client", "x-requested-with")}, "len": len(body), "body": body[:150000]})
    page.on("response", on_resp)

def dump(tag, calls):
    for i, c in enumerate(calls):
        print(tag, "CALL", i, c["method"], c["status"], c["len"], c["url"][:190], "POST", c["post"][:200], "HDR", json.dumps(c["hdr"]), flush=True)
        open(f"res_{tag}_c{i}.json", "w", encoding="utf-8").write(json.dumps(c, ensure_ascii=False))

def tictac():
    calls = []
    def act(page):
        hook(page, calls); time.sleep(10)
        try: page.get_by_text("Tout accepter", exact=True).first.click(timeout=1500)
        except Exception: pass
        time.sleep(3); n = len(calls)
        print("tt3 BTNS", page.evaluate("() => [...document.querySelectorAll('button')].map(b => (b.innerText||'').trim()).filter(t => t && t.length < 40).slice(0,30)"), flush=True)
        try: page.get_by_role("button", name="Rechercher", exact=True).first.click(timeout=5000)
        except Exception as e: print("tt3 CLICK ERR", str(e)[:200], flush=True)
        time.sleep(30)
        print("tt3 URL", page.url, flush=True)
        print("tt3 TEXT", page.inner_text("body")[:1800].replace("\n", " | "), flush=True)
        page.screenshot(path="res_tt3.png")
    try: StealthyFetcher.fetch("https://www.tictactrip.eu/search/lyon/paris", headless=False, solve_cloudflare=True, network_idle=False, timeout=150000, page_action=act)
    except Exception as e: print("tt3 ERR", str(e)[:250], flush=True)
    dump("tt3", calls)

def treni():
    calls = []
    def act(page):
        hook(page, calls)
        page.context.on("page", lambda p: print("tn3 NEWPAGE", p.url, flush=True))
        time.sleep(8)
        try: page.get_by_text("Tout accepter", exact=True).first.click(timeout=1500)
        except Exception: pass
        try: page.wait_for_selector("#form-reservation-simple", state="attached", timeout=20000)
        except Exception as e: print("tn3 NOFORM", page.url, page.evaluate("() => document.forms.length"), page.inner_text("body")[:300].replace("\n", " | "), flush=True)
        time.sleep(2)
        r = page.evaluate("""() => { const f = document.getElementById('form-reservation-simple'); const set = (id, v) => { const e = document.getElementById(id); if (e) e.value = v; };
          set('departureStationInput', 'urn:uic:stn:8772319'); set('arrivalStationInput', 'urn:uic:stn:8768600'); set('departureStationText', 'Lyon-Part-Dieu'); set('arrivalStationText', 'Paris-Gare-de-Lyon');
          set('check-in-output', '2027-01-20'); set('check-in', '20/01/2027'); set('departureTime', '06:00');
          return {action: f.action, vals: [...new FormData(f).entries()].map(e => e.join('='))} }""")
        print("tn3 FORM", json.dumps(r), flush=True)
        try: page.locator("#form-reservation-simple button[type=submit], #form-reservation-simple input[type=submit]").last.click(timeout=4000)
        except Exception as e:
            print("tn3 SUBMIT ERR", str(e)[:150], flush=True)
            page.evaluate("() => HTMLFormElement.prototype.submit.call(document.getElementById('form-reservation-simple'))")
        time.sleep(25)
        for p in page.context.pages:
            print("tn3 PAGE", p.url[:300], flush=True)
        last = page.context.pages[-1]
        print("tn3 TEXT", last.inner_text("body")[:1800].replace("\n", " | "), flush=True)
        last.screenshot(path="res_tn3.png")
    try: StealthyFetcher.fetch("https://trenitalia.fr/", headless=False, solve_cloudflare=True, network_idle=False, timeout=150000, page_action=act)
    except Exception as e: print("tn3 ERR", str(e)[:250], flush=True)
    dump("tn3", calls)

tictac(); treni()
