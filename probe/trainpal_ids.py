"""One-off capture of TrainPal station codes: type each city name in the home page's To box (no search is run) and keep the 'all stations' entry."""
import json, time
from scrapling.fetchers import StealthyFetcher

NAMES = list(json.load(open("cloud/omio_ids.json", encoding="utf-8")))
box = {"st": {}, "hot": []}
out = {}

def act(page):
    def on_resp(r):
        u = r.url
        try:
            if "queryStations" in u:
                kw = json.loads(r.request.post_data or "{}").get("keyword", "")
                box["st"][kw.lower()] = json.loads(r.text()).get("locationFullInfos") or []
            elif "getRecommendStations" in u:
                for cs in json.loads(r.text()).get("data", {}).get("countryHotStations", []):
                    box["hot"] += cs.get("hotStations", [])
        except Exception:
            pass
    page.on("response", on_resp)
    time.sleep(6)
    try: page.get_by_text("Accepter", exact=True).first.click(timeout=1500)
    except Exception: pass
    sel = "#tpl-search-toStation"
    for name in NAMES:
        try:
            page.locator(sel).click(timeout=5000); time.sleep(0.6)
            page.keyboard.press("Control+A"); page.keyboard.press("Delete")
            box["st"].clear()
            page.keyboard.type(name, delay=160)
            for _ in range(20):  # wait for the answer to the FULL word (the site debounces, early answers are for a prefix)
                time.sleep(0.5)
                if name in box["st"] or any(x["name"].lower().startswith(name) for x in box["hot"]): break
            time.sleep(0.8)
            found = box["st"].get(name) or [x for x in box["hot"] if x["name"].lower().startswith(name)]
            pick = next((x for x in found if x.get("type") == 0), found[0] if found else None)
            if pick:
                out[name] = {"code": pick["code"], "name": pick["name"], "countryCode": pick.get("countryCode", "FR")}
            else:
                print("NONE", name, flush=True)
        except Exception as e:
            print("ERR", name, str(e)[:120], flush=True)
        time.sleep(1.2)

try:
    StealthyFetcher.fetch("https://fr.mytrainpal.com/", headless=False, solve_cloudflare=True, network_idle=False, timeout=600000, page_action=act)
except Exception as e:
    print("FETCH ERR", str(e)[:200], flush=True)
json.dump(out, open("res_tp_ids.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("GOT", len(out), "of", len(NAMES), flush=True)
