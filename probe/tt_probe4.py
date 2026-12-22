"""Probe 4: direct results links. Tictactrip /results?..., Trenitalia webshop /purchase?... Logs only each seller's own API calls."""
import json, time
from scrapling.fetchers import StealthyFetcher

def run(tag, url, hosts, wait):
    calls = []
    def act(page):
        def on_resp(r):
            if any(h in r.url for h in hosts) and r.request.resource_type in ("xhr", "fetch"):
                try: body = r.text()
                except Exception: body = ""
                calls.append({"url": r.url, "status": r.status, "method": r.request.method, "post": (r.request.post_data or "")[:1500],
                              "hdr": {k: v[:60] for k, v in r.request.headers.items() if k.lower() in ("authorization", "x-api-key", "x-session-token", "token", "content-type")}, "len": len(body), "body": body[:200000]})
        page.on("response", on_resp)
        time.sleep(10)
        try: page.get_by_text("Tout accepter", exact=True).first.click(timeout=1500)
        except Exception: pass
        time.sleep(wait)
        print(tag, "URL", page.url[:250], flush=True)
        print(tag, "TEXT", page.inner_text("body")[:1500].replace("\n", " | "), flush=True)
        page.screenshot(path=f"res_{tag}.png")
    try: StealthyFetcher.fetch(url, headless=False, solve_cloudflare=True, network_idle=False, timeout=150000, page_action=act)
    except Exception as e: print(tag, "ERR", str(e)[:250], flush=True)
    for i, c in enumerate(calls):
        print(tag, "CALL", i, c["method"], c["status"], c["len"], c["url"][:200], "POST", c["post"][:150], "HDR", json.dumps(c["hdr"]), flush=True)
        open(f"res_{tag}_c{i}.json", "w", encoding="utf-8").write(json.dumps(c, ensure_ascii=False))

run("tt4", "https://www.tictactrip.eu/results?origin=Lyon&originId=485&destination=Paris&destinationId=628&outboundDate=2027-01-20", ("api.tictactrip.eu",), 35)
run("tn4", "https://webshop.trenitalia.fr/purchase?productType=ticket&origin=urn%3Auic%3Astn%3A8772319&destination=urn%3Auic%3Astn%3A8768600&departureDate=2027-01-20T06%3A00&returnDate=&passengers=%5B%7B%22type%22%3A%22PERSON%22%7D%5D", ("api.ds.trenitalia.fr",), 35)
