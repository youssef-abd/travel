"""Probe 2 for flight sites, one site per run (matrix). Prints compact results; never solves captchas."""
import json, re, sys, time
site = sys.argv[1]
PRICE = re.compile(r"(\d{2,4}(?:[.,]\d\d)?\s?€|€\s?\d{2,4}(?:[.,]\d\d)?)")

def http(url, hdr=None):
    from curl_cffi import requests as C
    r = C.get(url, impersonate="chrome", timeout=40, headers=hdr or {"accept": "application/json,text/html,*/*"})
    return r.status_code, r.text

def browser(url, tag, wait=40, hosts=("skypicker", "kiwi", "easyjet", "ryanair")):
    from scrapling.fetchers import StealthyFetcher
    calls = []
    def act(page):
        def on(r):
            if r.request.resource_type in ("xhr", "fetch") and any(h in r.url for h in hosts):
                try: b = r.text()
                except Exception: b = ""
                calls.append({"u": r.url, "s": r.status, "m": r.request.method, "post": (r.request.post_data or "")[:300], "n": len(b), "b": b[:300000]})
        page.on("response", on)
        time.sleep(10)
        for t in ("Tout accepter", "Accepter", "Accept all", "Accept", "Accepter et fermer", "J'accepte", "OK"):
            try: page.get_by_text(t, exact=True).first.click(timeout=1200); print(tag, "consent", t, flush=True); break
            except Exception: pass
        time.sleep(wait)
        print(tag, "URL", page.url[:200], flush=True)
        txt = page.inner_text("body"); print(tag, "TEXT", txt[:900].replace("\n", " | "), flush=True)
        print(tag, "PRICES", PRICE.findall(txt)[:10], flush=True)
        page.screenshot(path=f"res_{tag}.png")
    try: StealthyFetcher.fetch(url, headless=False, solve_cloudflare=False, network_idle=False, timeout=150000, page_action=act)
    except Exception as e: print(tag, "ERR", str(e)[:250], flush=True)
    for i, c in enumerate(calls):
        print(tag, "CALL", i, c["m"], c["s"], c["n"], c["u"][:170], "POST", c["post"][:100], flush=True)
        open(f"res_{tag}_c{i}.json", "w", encoding="utf-8").write(json.dumps(c, ensure_ascii=False))

if site == "ryanair":
    for o, d in (("BCN", "STN"), ("LYS", "BCN"), ("MRS", "BCN")):
        u = f"https://www.ryanair.com/api/booking/v4/fr-fr/availability?ADT=1&CHD=0&DateIn=&DateOut=2027-02-12&Destination={d}&Disc=0&INF=0&Origin={o}&TEEN=0&promoCode=&IncludeConnectingFlights=false&FlexDaysBeforeOut=0&FlexDaysOut=0&RoundTrip=false&ToUs=AGREED"
        try:
            s, t = http(u); print("ryanair", o, d, s, len(t), t[:300].replace("\n", " "), flush=True)
            if s == 200: open(f"res_ryanair_{o}{d}.json", "w", encoding="utf-8").write(t)
        except Exception as e: print("ryanair", o, d, "ERR", str(e)[:200], flush=True)
    browser("https://www.ryanair.com/fr/fr/trip/flights/select?adults=1&teens=0&children=0&infants=0&dateOut=2027-02-12&isConnectedFlight=false&discount=0&isReturn=false&promoCode=&originIata=BCN&destinationIata=STN", "ryanair_b", 35, ("ryanair",))
elif site == "easyjet":
    for u in ("https://www.easyjet.com/api/routepricing/v2/searchfares/GetLowestDailyFares?departureAirport=LYS&arrivalAirport=LGW&currency=EUR",
              "https://www.easyjet.com/en/cheap-flights/lyon", ):
        try:
            s, t = http(u); print("easyjet", u[-50:], s, len(t), t[:250].replace("\n", " "), PRICE.findall(t)[:5], flush=True)
        except Exception as e: print("easyjet", u[-40:], "ERR", str(e)[:200], flush=True)
    browser("https://www.easyjet.com/en/buy/flights?isOneWay=on&pid=www.easyjet.com&dep=LYS&dest=LGW&dd=2027-02-12&adult=1&child=0&infant=0", "easyjet_b", 40, ("easyjet",))
elif site == "kiwi":
    browser("https://www.kiwi.com/en/search/results/lyon-france/barcelona-spain/2027-02-12/no-return", "kiwi_b", 45, ("skypicker", "kiwi.com"))
