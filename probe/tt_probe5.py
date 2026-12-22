"""Probe 5: Trenitalia webshop deep link with the adult passenger type id; Tictactrip /results without clicking anything."""
import json, time, urllib.parse as up
from scrapling.fetchers import StealthyFetcher

def collect(page, calls, hosts):
    def on_resp(r):
        if any(h in r.url for h in hosts):
            try: body = r.text()
            except Exception: body = ""
            calls.append({"url": r.url, "status": r.status, "method": r.request.method, "post": (r.request.post_data or "")[:2500], "hdr": {k: v[:50] for k, v in r.request.headers.items()}, "len": len(body), "body": body[:250000]})
    page.on("response", on_resp)

def dump(tag, calls):
    for i, c in enumerate(calls):
        print(tag, "CALL", i, c["method"], c["status"], c["len"], c["url"][:170], "POST", c["post"][:160], flush=True)
        open(f"res_{tag}_c{i}.json", "w", encoding="utf-8").write(json.dumps(c, ensure_ascii=False))

def treni():
    calls = []
    q = {"productType": "ticket",
         "origin": json.dumps({"value": "urn:uic:stn:8772319", "label": "Lyon-Part-Dieu", "type": "stop"}, separators=(",", ":")),
         "destination": json.dumps({"value": "urn:uic:stn:8768600", "label": "Paris-Gare-de-Lyon", "type": "stop"}, separators=(",", ":")),
         "departureDate": "2027-01-20", "passengers": "1"}
    url = "https://webshop.trenitalia.fr/purchase?" + up.urlencode(q)
    def act(page):
        collect(page, calls, ("api.ds.trenitalia.fr/webshop-engine",))
        time.sleep(8)
        page.goto(url, wait_until="domcontentloaded"); time.sleep(35)
        print("tn7 URL", page.url[:200], flush=True)
        page.screenshot(path="res_tn7.png")
    try: StealthyFetcher.fetch("https://webshop.trenitalia.fr/purchase", headless=False, solve_cloudflare=True, network_idle=False, timeout=170000, page_action=act)
    except Exception as e: print("tn7 ERR", str(e)[:250], flush=True)
    dump("tn7", calls)

def tictac():
    calls = []
    def act(page):
        collect(page, calls, ("api.tictactrip.eu",))
        time.sleep(40)
        print("tt7 URL", page.url[:250], flush=True)
        print("tt7 TEXT", page.inner_text("body")[:1800].replace("\n", " | "), flush=True)
        page.screenshot(path="res_tt7.png")
    try: StealthyFetcher.fetch("https://www.tictactrip.eu/results?origin=Lyon&originId=485&destination=Paris&destinationId=628&outboundDate=2027-01-20&passengers=" + up.quote(json.dumps([json.dumps({"id": 0, "category": "ADULT", "age": 30, "discountCards": []}, separators=(",", ":"))], separators=(",", ":")), safe=""), headless=False, solve_cloudflare=False, network_idle=False, timeout=170000, page_action=act)
    except Exception as e: print("tt7 ERR", str(e)[:250], flush=True)
    dump("tt7", calls)

treni(); tictac()
