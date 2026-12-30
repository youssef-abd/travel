"""THROWAWAY (2026-12-30): which journey types does TrainPal's train results list hold (buses?). Prints counts only, generic routes."""
import collections, datetime, sys
sys.path.insert(0, "../cloud")
import trainpal

orig = trainpal.parse


def spy(solutions, lnk):
    c = collections.Counter()
    for s in solutions:
        c[("journeyType", s.get("journeyType"))] += 1
        c[("enabled", s.get("isEnabled", True))] += 1
        for t in s.get("transports", []):
            c[("transport", t.get("transportType"), (t.get("displayName") or "")[:14])] += 1
    print("TPTYPES", sorted(c.items(), key=lambda kv: -kv[1])[:14], flush=True)
    bus = [s for s in solutions if s.get("journeyType") == "Bus" or any(t.get("transportType") == "bus" for t in s.get("transports", []))]
    for s in bus[:2]:
        f = s.get("cheapestFarePackage") or {}
        print("TPBUS", s.get("departureDateTime"), s.get("arrivalDateTime"), (f.get("discountTotalPrice") or f.get("originTotalPrice") or {}).get("price"), s.get("isEnabled"), [t.get("displayName") for t in s.get("transports", [])][:3], flush=True)
    return orig(solutions, lnk)


trainpal.parse = spy
date = (datetime.date.today() + datetime.timedelta(days=12)).isoformat()
try:
    rows, _ = trainpal.search(sys.argv[1], sys.argv[2], date)
    print("TPROWS", len(rows), flush=True)
except Exception as e:
    print("TPERR", str(e)[:200], flush=True)
