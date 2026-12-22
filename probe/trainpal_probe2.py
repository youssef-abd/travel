"""TrainPal probe 2: deep link with real codes + station autocomplete capture."""
import json, re, time, urllib.parse as up
from scrapling.fetchers import StealthyFetcher
calls = []

def link(a, b, date):
    def st(code, name): return f"[CountryCode]=FR&{{k}}[TranslatedName]={name}&{{k}}[LocationCode]={code}&{{k}}[LocationType]=1&{{k}}[Ename]={name}"
    q = (f"fromStationDetail[CountryCode]=FR&fromStationDetail[TranslatedName]={a[1]}&fromStationDetail[LocationCode]={a[0]}&fromStationDetail[LocationType]=1&fromStationDetail[Ename]={a[1]}"
         f"&toStationDetail[CountryCode]=FR&toStationDetail[TranslatedName]={b[1]}&toStationDetail[LocationCode]={b[0]}&toStationDetail[LocationType]=1&toStationDetail[Ename]={b[1]}"
         f"&outwardDate={date}T06:00:00&outwardTimeType=0&inwardDate=&inwardTimeType=0&passengers[Child]=0&passengers[Adult]=1&passengers[Senior]=0&passengers[Infant]=0&passengers[Youth]=0&tripTab=train&tripType=single&useUserPassenger=1&isEurostar=0&fromSource=homePage&businessType=eu_train")
    return "https://fr.mytrainpal.com/train-tickets?" + up.quote(q, safe="=&[]():")

def hook(page, tag):
    def on_resp(r):
        if "restapi" in r.url and "saveLogInfo" not in r.url:
            try: body = r.text()
            except Exception: body = ""
            calls.append({"tag": tag, "url": r.url, "status": r.status, "post": (r.request.post_data or "")[-700:], "len": len(body), "body": body[:200000]})
    page.on("response", on_resp)

def results(page):
    hook(page, "results"); time.sleep(8)
    try: page.get_by_text("Accepter", exact=True).first.click(timeout=1500)
    except Exception: pass
    time.sleep(22)
    print("RURL", page.url[:200], flush=True)
    t = page.inner_text("body"); open("res_tp_r.txt", "w", encoding="utf-8").write(t)
    page.screenshot(path="res_tp_r.png"); print("RTEXT", t[:900].replace("\n", " | "), flush=True)

def autocomplete(page):
    hook(page, "ac"); time.sleep(6)
    try: page.get_by_text("Accepter", exact=True).first.click(timeout=1500)
    except Exception: pass
    box = page.locator("#tpl-search-toStation")
    box.click(timeout=5000); time.sleep(1)
    page.keyboard.type("Barcel", delay=180); time.sleep(4)
    page.screenshot(path="res_tp_ac.png"); print("ACTEXT", page.inner_text("body")[:500].replace("\n", " | "), flush=True)

for fn, url in ((results, link(("FR000059664", "Lyon (Toutes les gares)"), ("FR000059699", "Paris (Toutes les gares)"), "2027-01-20")), (autocomplete, "https://fr.mytrainpal.com/")):
    try: StealthyFetcher.fetch(url, headless=False, solve_cloudflare=True, network_idle=False, timeout=200000, page_action=fn)
    except Exception as e: print("ERR", fn.__name__, str(e)[:300], flush=True)
for i, c in enumerate(calls):
    print("CALL", i, c["tag"], c["status"], c["len"], c["url"].split("restapi/")[-1][:80], flush=True)
    open(f"res_tp_c{i}.json", "w", encoding="utf-8").write(json.dumps(c, ensure_ascii=False))
