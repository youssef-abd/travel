"""TrainPal (Trip.com group) probe: fill the home form, log the results URL and every restapi/soa2 call."""
import json, re, sys, time
from scrapling.fetchers import StealthyFetcher
O, D, DATE = (sys.argv[1:4] + ["Lyon", "Paris", "2027-01-20"])[:3] if len(sys.argv) > 3 else ("Lyon", "Paris", "2027-01-20")
calls = []

def act(page):
    def on_resp(r):
        u = r.url
        if "restapi" in u or "soa2" in u or "/api/" in u:
            try: body = r.text()
            except Exception: body = ""
            calls.append({"url": u, "status": r.status, "post": (r.request.post_data or "")[:1500], "len": len(body), "body": body[:60000]})
    page.on("response", on_resp)
    time.sleep(6)
    for t in ("Accepter", "Tout accepter", "Accepter tout", "Accept all", "OK"):
        try: page.get_by_text(t, exact=True).first.click(timeout=1500); print("consent", t, flush=True); break
        except Exception: pass
    inputs = page.evaluate("() => [...document.querySelectorAll('input,button,[role=combobox]')].slice(0,40).map(e => [e.tagName, e.id, e.name, e.placeholder, e.getAttribute('aria-label'), (e.innerText||'').slice(0,30)])")
    print("INPUTS", json.dumps(inputs, ensure_ascii=False), flush=True)
    page.screenshot(path="res_tp_home.png")
    try:
        box = page.locator("input").first
        box.click(timeout=4000); time.sleep(1); box.fill(O); time.sleep(3)
        page.screenshot(path="res_tp_sugg1.png")
        print("SUGG1", page.inner_text("body")[:600].replace("\n", " | "), flush=True)
        page.get_by_text(O, exact=False).nth(1).click(timeout=4000); time.sleep(1.5)
        box2 = page.locator("input").nth(1)
        box2.click(timeout=4000); box2.fill(D); time.sleep(3)
        page.get_by_text(D, exact=False).nth(1).click(timeout=4000); time.sleep(1.5)
        page.screenshot(path="res_tp_filled.png")
        print("AFTER", page.inner_text("body")[:600].replace("\n", " | "), flush=True)
    except Exception as e:
        print("FORM ERR", str(e)[:300], flush=True)
    try:
        page.get_by_role("button", name=re.compile("Rechercher|Search", re.I)).first.click(timeout=4000)
    except Exception as e:
        print("SEARCH ERR", str(e)[:200], flush=True)
    time.sleep(25)
    print("URL", page.url, flush=True)
    page.screenshot(path="res_tp_results.png")
    t = page.inner_text("body"); open("res_tp_results.txt", "w", encoding="utf-8").write(t)
    print("TEXT", t[:1200].replace("\n", " | "), flush=True)
    print("PRICES", re.findall(r"\d+[,.]?\d*\s?€|€\s?\d+[,.]?\d*", t)[:12], flush=True)

try:
    StealthyFetcher.fetch("https://fr.mytrainpal.com/", headless=False, solve_cloudflare=True, network_idle=False, timeout=200000, page_action=act)
except Exception as e:
    print("ERR", str(e)[:300], flush=True)
for i, c in enumerate(calls):
    print("CALL", i, c["status"], c["len"], c["url"][:160], "POST", c["post"][:200], flush=True)
    open(f"res_tp_call{i}.json", "w", encoding="utf-8").write(json.dumps(c, ensure_ascii=False))
