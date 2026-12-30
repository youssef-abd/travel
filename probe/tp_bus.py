"""THROWAWAY (2026-12-30): which calls does TrainPal's results page make with tripTab=bus, and what do they hold? Generic routes only. Never touches the puzzle."""
import datetime, json, sys, time
sys.path.insert(0, "../cloud")
import trainpal
from base import consent, fetch

a, b = trainpal.ids(sys.argv[1]), trainpal.ids(sys.argv[2])
date = (datetime.date.today() + datetime.timedelta(days=12)).isoformat()
lnk = trainpal.link(a, b, date).replace("tripTab=train", "tripTab=bus").replace("businessType=eu_train", "businessType=eu_bus")
calls = []


def act(page):
    def on(r):
        if "restapi/soa2" in r.url:
            try: j = json.loads(r.text())
            except Exception: j = {}
            d = j.get("data") or {}
            keys = list(d.keys())[:8] if isinstance(d, dict) else []
            sl = d.get("solutionList") if isinstance(d, dict) else None
            calls.append((r.url.split("soa2/")[-1].split("?")[0], r.status, len(sl) if isinstance(sl, list) else None, keys))
            if isinstance(sl, list) and sl:
                s = sl[0]; f = s.get("cheapestFarePackage") or {}
                print("TBSAMPLE", s.get("journeyType"), s.get("departureDateTime"), s.get("arrivalDateTime"), (f.get("discountTotalPrice") or f.get("originTotalPrice") or {}).get("price"), [t.get("transportType") for t in s.get("transports", [])][:3], [t.get("displayName") for t in s.get("transports", [])][:2], flush=True)
    page.on("response", on)
    time.sleep(14); consent(page, ("Accepter",))
    try: puzzle = page.get_by_text("puzzle").first.is_visible(timeout=1500)
    except Exception: puzzle = False
    print("TBPUZZLE", puzzle, flush=True)
    time.sleep(25)
    print("TBURL", page.url[:150], flush=True)
    print("TBTEXT", " ".join(page.inner_text("body").split())[:350], flush=True)


try:
    fetch(lnk, act)
except Exception as e:
    print("TBERR", str(e)[:200], flush=True)
for c in calls:
    print("TBCALL", c, flush=True)
