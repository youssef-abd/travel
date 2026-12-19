"""Cloud probe for flight sites: one site per run. Loads a generic test route (Lyon -> Barcelona), records whether the
site answers, is blocked, and whether prices show up in the page or in JSON calls. Never solves captchas."""
import json, re, sys, time
from scrapling.fetchers import StealthyFetcher

FROM, TO, OUT, BACK = "LYS", "BCN", "2027-02-12", "2027-02-16"
SITES = {
 "google":   [f"https://www.google.com/travel/flights?q=Flights%20to%20{TO}%20from%20{FROM}%20on%20{OUT}%20through%20{BACK}&curr=EUR&hl=en"],
 "kayak":    [f"https://www.kayak.fr/flights/{FROM}-{TO}/{OUT}/{BACK}?sort=price_a"],
 "skyscanner": [f"https://www.skyscanner.fr/transport/vols/{FROM.lower()}/{TO.lower()}/270212/270216/?adultsv2=1&currency=EUR"],
 "kiwi":     [f"https://www.kiwi.com/fr/search/results/lyon-france/barcelona-spain/{OUT}/{BACK}"],
 "liligo":   ["https://www.liligo.fr/"],
 "jetcost":  ["https://www.jetcost.fr/"],
 "edreams":  [f"https://www.edreams.fr/travel/#results/type=R;dep={OUT};from={FROM};to={TO};ret={BACK};collectionmethod=false;airlinescodes=false;internalSearch=true"],
 "azair":    [f"https://www.azair.eu/azfin.php?searchtype=flexi&tp=0&isOneway=return&srcAirport=Lyon+%5BLYS%5D&srcap0=&srcFreeAirport=&srcTypedText=lyo&srcFreeTypedText=&srcMC=&dstAirport=Barcelona+%5BBCN%5D&dstap0=&dstFreeAirport=&dstTypedText=bar&dstFreeTypedText=&dstMC=&adults=1&children=0&infants=0&minHourStay=0%3A45&maxHourStay=23%3A20&minHourOutbound=0%3A00&maxHourOutbound=24%3A00&minHourInbound=0%3A00&maxHourInbound=24%3A00&dstFreeAirport=&depdate=12.2.2027&arrdate=16.2.2027&minDaysStay=3&maxDaysStay=5&nodates_cal=1&samedep=true&samearr=true&minHourStay=0%3A45&maxChng=1&isBus=0&isTrain=0&currency=EUR&indexSubmit=Search"],
 "ryanair":  [f"https://www.ryanair.com/api/farfnd/v4/oneWayFares?departureAirportIataCode={FROM}&outboundDepartureDateFrom=2027-02-01&outboundDepartureDateTo=2027-03-01&currency=EUR&limit=10",
              f"https://www.ryanair.com/api/farfnd/v4/oneWayFares/{FROM}/{TO}/cheapestPerDay?outboundMonthOfDate=2027-02-01&currency=EUR"],
 "easyjet":  [f"https://www.easyjet.com/en/cheap-flights/lyon", f"https://www.easyjet.com/api/routepricing/v2/searchfares/GetLowestDailyFares?departureAirport={FROM}&arrivalAirport={TO}&currency=EUR"],
 "transavia": ["https://www.transavia.com/fr-FR/accueil/"],
 "volotea":  ["https://www.volotea.com/fr/"],
}
BLOCK = re.compile(r"captcha|verify you are human|access denied|unusual traffic|are you a robot|pardon our interruption|request blocked|px-captcha|just a moment|incapsula|datadome|bot", re.I)
PRICE = re.compile(r"(\d{2,4}(?:[.,]\d\d)?\s?€|€\s?\d{2,4}(?:[.,]\d\d)?)")
site = sys.argv[1]; out = {"site": site, "tries": []}

def api(url):
    from curl_cffi import requests as C
    r = C.get(url, impersonate="chrome", timeout=30, headers={"accept": "application/json,text/html,*/*"})
    return {"url": url, "mode": "http", "status": r.status_code, "len": len(r.text), "head": r.text[:700], "prices": PRICE.findall(r.text)[:8], "blocked": bool(BLOCK.search(r.text[:3000]))}

for url in SITES[site]:
    if site in ("ryanair", "azair") or "/api/" in url:
        try: out["tries"].append(api(url))
        except Exception as e: out["tries"].append({"url": url, "mode": "http", "error": f"{type(e).__name__}: {str(e)[:200]}"})
    t = {"url": url, "mode": "browser", "json": []}
    def act(page, t=t):
        try:
            page.set_default_timeout(20000)
            def on(r):
                try:
                    if "json" in (r.headers.get("content-type") or "") and r.status == 200:
                        b = r.text()
                        if PRICE.search(b) or re.search(r'"(price|amount|fare|total)"', b): t["json"].append({"u": r.url[:160], "n": len(b), "ex": b[:160]})
                except Exception: pass
            page.on("response", on)
            time.sleep(14)
            for lab in ("Tout accepter", "Accepter", "Accept all", "Alles akzeptieren", "J'accepte", "Accepter et fermer", "OK"):
                try: page.get_by_text(lab, exact=True).first.click(timeout=1500); break
                except Exception: pass
            time.sleep(16)
            t["final"] = page.url[:200]; t["title"] = page.title()
            body = page.inner_text("body"); t["len"] = len(body); t["text"] = re.sub(r"\s*\n\s*", " | ", body)[:900]
            t["prices"] = PRICE.findall(body)[:10]; t["blocked"] = bool(BLOCK.search(body[:4000]))
            page.screenshot(path=f"flt_{site}.png", timeout=8000)
        except Exception as e:
            t["error"] = f"{type(e).__name__}: {str(e)[:200]}"
    try:
        r = StealthyFetcher.fetch(url, headless=False, solve_cloudflare=True, network_idle=False, timeout=120000, page_action=act)
        t["status"] = r.status
    except Exception as e:
        t["error"] = t.get("error") or f"{type(e).__name__}: {str(e)[:200]}"
    t["json"] = t["json"][:6]; out["tries"].append(t)
json.dump(out, open(f"flt_{site}.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False)[:1500])
