"""Capture the JSON calls omio.fr makes for one generic search (Lyon-Barcelona), to see if a direct API replay is possible. No cookies are saved."""
import datetime, json, os, sys, time
sys.path.insert(0, "../cloud")
from scrapling.fetchers import StealthyFetcher
IDS = json.load(open("../cloud/omio_ids.json", encoding="utf-8"))
o, d = IDS["lyon"], IDS["barcelona"]
log = []
def act(page):
    page.set_default_timeout(25000)
    def on(r):
        try:
            ct = r.headers.get("content-type") or ""
            if "json" not in ct: return
            q = r.request
            body = r.text()
            log.append({"url": r.url[:400], "method": q.method, "status": r.status, "size": len(body), "post": (q.post_data or "")[:1500],
                        "req_headers": {k: v for k, v in q.headers.items() if k.lower() not in ("cookie", "authorization")}, "body": body})
        except Exception: pass
    page.on("response", on)
    time.sleep(5)
    for t in ("Accepter et fermer", "Tout accepter", "Accepter", "OK"):
        try: page.get_by_text(t, exact=True).first.click(timeout=1800); break
        except Exception: pass
    page.screenshot(path="omio_home.png", timeout=8000)
    page.wait_for_selector("input[name=departure_fk]", state="attached", timeout=40000)
    dt = (datetime.date.today() + datetime.timedelta(days=60)).strftime("%d/%m/%Y")
    page.evaluate("""([o, d, date]) => { const f = document.querySelector('input[name=departure_fk]').form;
      f.querySelector('input[name=departure_fk]').value = o; f.querySelector('input[name=arrival_fk]').value = d;
      f.querySelector('input[name=departure_date]').value = date; const t = f.querySelector('input[name=travel_mode]'); if (t) t.value = 'train';
      HTMLFormElement.prototype.submit.call(f) }""", [o, d, dt])
    time.sleep(60)
    pg = page.context.pages[-1]
    open("omio_url.txt", "w").write(pg.url)
    pg.screenshot(path="omio_res.png", timeout=8000)
try:
    StealthyFetcher.fetch("https://www.omio.fr/", headless=False, solve_cloudflare=True, network_idle=False, timeout=200000, page_action=act)
except Exception as e:
    print(e)
json.dump([{k: v for k, v in e.items() if k != "body"} for e in log], open("omio_calls.json", "w"), indent=1)
for i, e in enumerate(sorted(log, key=lambda e: -e["size"])[:6]):
    if e["size"] > 3000: open(f"omio_body{i}.json", "w", encoding="utf-8").write(e["body"])
