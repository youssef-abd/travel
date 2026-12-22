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
    def act(page):
        collect(page, calls, ("api.ds.trenitalia.fr/webshop-engine",))
        time.sleep(12)
        conf = next((c for c in calls if c["url"].endswith("points-of-sale/configuration") and c["body"]), None)
        pts = json.loads(conf["body"]).get("passengerTypes", []) if conf else []
        print("tn5 PTYPES", json.dumps(pts)[:700], flush=True)
        adult = next((p for p in pts if p.get("isDefault")), pts[0] if pts else None)
        if not adult:
            print("tn5 NOADULT", flush=True); return
        q = {"productType": "ticket",
             "origin": json.dumps({"value": "urn:uic:stn:8772319", "label": "Lyon-Part-Dieu", "type": "stop"}, separators=(",", ":")),
             "destination": json.dumps({"value": "urn:uic:stn:8768600", "label": "Paris-Gare-de-Lyon", "type": "stop"}, separators=(",", ":")),
             "departureDate": "2027-01-20", "passengers": json.dumps([{"passengerTypeId": adult["id"]}], separators=(",", ":"))}
        url = "https://webshop.trenitalia.fr/purchase?" + up.urlencode(q)
        n = len(calls)
        page.goto(url, wait_until="domcontentloaded"); time.sleep(35)
        print("tn5 URL", page.url[:300], flush=True)
        print("tn5 TEXT", page.inner_text("body")[:2000].replace("\n", " | "), flush=True)
        page.screenshot(path="res_tn5.png")
        print("tn5 NEWCALLS", [c["url"].split("webshop-engine/")[-1][:80] for c in calls[n:]], flush=True)
    try: StealthyFetcher.fetch("https://webshop.trenitalia.fr/purchase", headless=False, solve_cloudflare=True, network_idle=False, timeout=170000, page_action=act)
    except Exception as e: print("tn5 ERR", str(e)[:250], flush=True)
    dump("tn5", calls)

def tictac():
    calls = []
    def act(page):
        collect(page, calls, ("api.tictactrip.eu",))
        time.sleep(40)
        print("tt5 URL", page.url[:250], flush=True)
        print("tt5 TEXT", page.inner_text("body")[:1800].replace("\n", " | "), flush=True)
        page.screenshot(path="res_tt5.png")
    try: StealthyFetcher.fetch("https://www.tictactrip.eu/results?origin=Lyon&originId=485&destination=Paris&destinationId=628&outboundDate=2027-01-20", headless=False, solve_cloudflare=True, network_idle=False, timeout=170000, page_action=act)
    except Exception as e: print("tt5 ERR", str(e)[:250], flush=True)
    dump("tt5", calls)

treni(); tictac()
