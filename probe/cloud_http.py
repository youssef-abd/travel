"""Plain-HTTP and TLS-impersonation probe of the sources; run locally and in GitHub Actions to compare."""
import datetime, json, sys
import requests
from curl_cffi import requests as C
d = datetime.date.today() + datetime.timedelta(days=21)
FLIX = ("https://global.api.flixbus.com/search/service/v4/search?from_city_id=40df89c1-8646-11e6-9066-549f350fcb0c&to_city_id=40e086ed-8646-11e6-9066-549f350fcb0c"
        "&departure_date=%s&products=%%7B%%22adult%%22%%3A1%%7D&currency=EUR&locale=en&search_by=cities&include_after_midnight_rides=1" % d.strftime("%d.%m.%Y"))
TL = ("https://www.thetrainline.com/book/results?journeySearchType=single&origin=urn%3Atrainline%3Ageneric%3Aloc%3A4676&destination=urn%3Atrainline%3Ageneric%3Aloc%3A6625"
      "&outwardDate=" + d.isoformat() + "T08%3A00%3A00&outwardDateType=departAfter&selectedTab=train&lang=fr")
T = {
 "flixbus search API": FLIX,
 "trainline results page": TL,
 "omio home": "https://www.omio.fr/",
 "blablacar bus home": "https://www.blablacar.fr/bus",
 "ouigo home": "https://www.ouigo.com/",
 "ouigo stations API": "https://mdw.api-fr.ouigo.com/api/Data/GetStationsNotServed",
 "sncf-connect home": "https://www.sncf-connect.com/",
 "bahn.de home": "https://www.bahn.de/",
 "bahn.de journey API": "https://www.bahn.de/web/api/reiseloesung/orte?suchbegriff=Lyon&typ=ALL&limit=3",
}
def show(name, how, r):
    t = r.text
    flags = [k for k in ("datadome", "captcha", "just a moment", "access denied", "OPS_BLOCKED") if k.lower() in t.lower()[:30000]]
    print(f"{name:24} {how:11} {r.status_code} len={len(t):7} {flags}", flush=True)
for n, u in T.items():
    for how, fn in (("plain", lambda u: requests.get(u, timeout=25, headers={"User-Agent": "Mozilla/5.0"})),
                    ("impersonate", lambda u: C.get(u, impersonate="chrome", timeout=25))):
        try:
            show(n, how, fn(u))
        except Exception as e:
            print(f"{n:24} {how:11} ERR {str(e)[:80]}", flush=True)
