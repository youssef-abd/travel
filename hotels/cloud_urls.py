"""Which URL variants of a site load from a cloud IP? python cloud_urls.py <name> then reads CASES below. One fresh browser per case; prints CASE lines (status, cards, title)."""
import os, re, sys, time
from scrapling.fetchers import StealthyFetcher
Q = "destination=Lyon&startDate=2027-02-10&endDate=2027-02-12&adults=2&rooms=1&sort=RECOMMENDED"
CASES = {
 "fr.hotels.com/Hotel-Search": f"https://fr.hotels.com/Hotel-Search?{Q}",
 "www.hotels.com/Hotel-Search": f"https://www.hotels.com/Hotel-Search?{Q}",
 "uk.hotels.com/Hotel-Search": f"https://uk.hotels.com/Hotel-Search?{Q}",
 "de.hotels.com/Hotel-Search": f"https://de.hotels.com/Hotel-Search?{Q}",
 "es.hotels.com/Hotel-Search": f"https://es.hotels.com/Hotel-Search?{Q}",
 "fr.hotels.com/ home": "https://fr.hotels.com/",
 "www.hotels.com/ home": "https://www.hotels.com/",
 "expedia.fr home": "https://www.expedia.fr/",
}
K = "hotels/lyon-c32643/2027-02-10/2027-02-12/2adults"
KAYAK = {d: f"https://{d}/{K}" for d in ("www.kayak.fr", "www.kayak.com", "www.momondo.fr", "www.momondo.com", "www.hotelscombined.fr", "www.hotelscombined.com", "www.cheapflights.fr")}
if len(sys.argv) > 1 and sys.argv[1] == "kayak":
    CASES = KAYAK
for name, url in CASES.items():
    t = time.time()
    try:
        r = StealthyFetcher.fetch(url, headless=not os.environ.get("HOTELS_HEADFUL"), network_idle=False, timeout=90000, page_action=lambda p: time.sleep(25 if len(sys.argv) > 1 else 10))
        h = r.html_content or ""
        print(f"CASE {name} status={r.status} cards={h.count('lodging-card-responsive')} len={len(h)} final={r.url[:70]} polled={'hotels/poll' in h} title={(re.findall(r'<title>(.*?)</title>', h, re.S) or [''])[0][:50]!r} secs={int(time.time()-t)}", flush=True)
    except Exception as e:
        print(f"CASE {name} ERR {type(e).__name__} {str(e)[:100]}", flush=True)
