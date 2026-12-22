"""One-off capture of Trenitalia station ids (urn:uic:stn:...): type each city slowly in the home page's From box (no search) and keep what api.ds.trenitalia.fr/sales/places answers."""
import json, time, unicodedata
from scrapling.fetchers import StealthyFetcher

NAMES = ["paris", "lyon", "marseille", "nice", "milan", "milano", "turin", "torino", "venise", "venezia", "rome", "roma", "florence", "firenze", "naples", "napoli",
         "bologne", "bologna", "genes", "genova", "verone", "verona", "chambery", "modane", "avignon", "aix-en-provence", "toulon", "cannes", "antibes", "saint-raphael",
         "brescia", "padoue", "padova", "salerne", "salerno", "pise", "pisa", "vintimille", "ventimiglia", "monaco", "lausanne", "geneve", "zurich", "barcelone"]
fold = lambda t: "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
pool, out = {}, {}

def act(page):
    def on_resp(r):
        if "/sales/places" in r.url:
            try:
                for p in json.loads(r.text()).get("places", []):
                    pool[p["id"]] = p["name"]
            except Exception: pass
    page.on("response", on_resp)
    time.sleep(8)
    try: page.get_by_text("Tout accepter", exact=True).first.click(timeout=1500)
    except Exception: pass
    for name in NAMES:
        try:
            box = page.locator("#departureStationText")
            box.click(timeout=4000); time.sleep(0.5)
            page.keyboard.press("Control+A"); page.keyboard.press("Delete")
            page.keyboard.type(name, delay=420); time.sleep(3)
            page.keyboard.press("Escape")
            found = [[i, n] for i, n in pool.items() if fold(n).startswith(fold(name)[:5]) or fold(name)[:5] in fold(n)]
            out[name] = found
            print("GOT", name, len(found), [n for _, n in found][:6], flush=True)
        except Exception as e:
            print("ERR", name, str(e)[:100], flush=True)
        time.sleep(1)

try: StealthyFetcher.fetch("https://trenitalia.fr/", headless=False, solve_cloudflare=True, network_idle=False, timeout=600000, page_action=act)
except Exception as e: print("FETCH ERR", str(e)[:200], flush=True)
json.dump({"pool": pool, "by_name": out}, open("res_tn_ids.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("POOL", len(pool), flush=True)
