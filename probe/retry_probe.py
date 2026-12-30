"""THROWAWAY (2026-12-30): retry of the flight sites that failed on 2026-12-23 + TrainPal buses. One case per matrix job, generic routes only.
Never clicks a challenge by hand; Scrapling's own Cloudflare solver is used once (owner lifted the rule on 2026-12-27), nothing else."""
import json, re, sys, time
from scrapling.fetchers import StealthyFetcher

case = sys.argv[1]
D = "2027-02-12"
CASES = {
    "jetcost": ("https://www.jetcost.fr/vols/LYS-BCN/2027-02-12", True),
    "liligo": ("https://www.liligo.fr/vols/LYS-BCN/2027-02-12", True),
    "lastminute": ("https://www.fr.lastminute.com/vols/LYS-BCN/2027-02-12", True),
    "easyjet_a": ("https://www.easyjet.com/fr/billets-avion/lyon/barcelone", False),
    "easyjet_b": ("https://www.easyjet.com/fr/vols/lyon-barcelone", False),
    "easyjet_c": ("https://www.easyjet.com/fr/funnel/outbound?dep=LYS&dest=BCN&departureDate=2027-02-12&adults=1&isOneWay=true", False),
    "wizz": ("https://wizzair.com/fr-fr/booking/select-flight/LYS/BCN/2027-02-12/null/1/0/0/null", False),
    "wizz2": ("https://wizzair.com/fr-fr/flights/timetable/lyon-lys/barcelona-bcn", False),
    "tp_bus_a": ("https://fr.mytrainpal.com/bus-tickets?fromStationDetail[CountryCode]=FR&fromStationDetail[TranslatedName]=Lyon&fromStationDetail[LocationType]=1&toStationDetail[CountryCode]=FR&toStationDetail[TranslatedName]=Paris&toStationDetail[LocationType]=1&outwardDate=2027-02-12T00:00:00&passengers[Adult]=1&tripType=single&businessType=eu_bus", False),
}
url, cf = CASES[case]
calls = []


def act(page):
    def on(r):
        if r.request.resource_type in ("xhr", "fetch"):
            try: b = r.text()
            except Exception: b = ""
            calls.append({"u": r.url, "s": r.status, "m": r.request.method, "n": len(b), "b": b[:300000]})
    page.on("response", on)
    time.sleep(12)
    for t in ("Tout accepter", "Accepter", "Accept all", "Accepter et fermer", "J'accepte", "OK", "Accepter tout"):
        try: page.get_by_text(t, exact=True).first.click(timeout=1200); print(case, "consent", t, flush=True); break
        except Exception: pass
    time.sleep(35)
    txt = page.inner_text("body")
    print(case, "URL", page.url[:160], "TITLE", page.title()[:70], flush=True)
    print(case, "TEXT", re.sub(r"\s+", " ", txt)[:500], flush=True)
    print(case, "PRICES", re.findall(r"(\d{2,4}(?:[.,]\d\d)?\s?€|€\s?\d{2,4}(?:[.,]\d\d)?)", txt)[:10], flush=True)
    page.screenshot(path=f"res_{case}.png")


try:
    StealthyFetcher.fetch(url, headless=False, solve_cloudflare=cf, network_idle=False, timeout=170000, page_action=act)
except Exception as e:
    print(case, "ERR", str(e)[:250], flush=True)
for c in sorted([c for c in calls if c["n"] > 2500], key=lambda c: -c["n"])[:7]:
    print(case, "BIG", c["m"], c["s"], c["n"], c["u"][:170], flush=True)
    if "searchList" in c["u"] or "flight" in c["u"].lower() or "fare" in c["u"].lower():
        try:
            d = json.loads(c["b"])
            print(case, "   keys", list(d.keys())[:8], list((d.get("data") or {}).keys())[:10] if isinstance(d.get("data"), dict) else "", flush=True)
        except Exception:
            pass
