"""Hotels.com from a cloud IP, new angles: who sends the 429 (headers/body), plain-HTTP variants, a warm-up through expedia.fr in the same browser, and the other Expedia-group brands. Prints HCOM lines."""
import os, re, sys, time
from curl_cffi import requests as C
from scrapling.fetchers import StealthyFetcher
def say(*a): print("HCOM", *a, flush=True)
Q = "destination=Lyon&startDate=2027-02-10&endDate=2027-02-12&adults=2&rooms=1&sort=RECOMMENDED"
# 1) who answers 429
for name, url, kw in [("curl chrome fr.hotels.com", f"https://fr.hotels.com/Hotel-Search?{Q}", {}), ("curl chrome www.hotels.com robots", "https://www.hotels.com/robots.txt", {}),
                      ("curl safari-ios", f"https://fr.hotels.com/Hotel-Search?{Q}", {"impersonate": "safari17_2_ios"}), ("curl firefox", f"https://fr.hotels.com/Hotel-Search?{Q}", {"impersonate": "firefox133"}),
                      ("curl m.hotels.com", "https://m.hotels.com/", {}), ("curl api graphql", "https://fr.hotels.com/graphql", {}), ("curl expedia.fr (control)", "https://www.expedia.fr/robots.txt", {})]:
    try:
        r = C.get(url, impersonate=kw.get("impersonate", "chrome"), timeout=30, headers={"accept-language": "fr-FR,fr;q=0.9"})
        h = {k.lower(): v for k, v in r.headers.items()}
        say(name, r.status_code, len(r.text), "server=", h.get("server"), "via=", h.get("via"), "x-cache=", h.get("x-cache"), "retry-after=", h.get("retry-after"), "cf-ray=", h.get("cf-ray"), "akamai=", [k for k in h if "akamai" in k or "x-akam" in k][:2], "| body:", re.sub(r"\s+", " ", r.text)[:160].replace("\n", " "))
    except Exception as e:
        say(name, "ERR", str(e)[:100])
# 2) warm-up: visit expedia.fr (works), then go to hotels.com in the SAME browser
def warm(page):
    out = {}
    time.sleep(6)
    for nm, u in [("hotels.com after warm-up", f"https://fr.hotels.com/Hotel-Search?{Q}")]:
        try:
            resp = page.goto(u, wait_until="domcontentloaded", timeout=40000); time.sleep(8)
            say(nm, resp.status if resp else None, page.url[:70], "cards=", page.content().count("lodging-card-responsive"))
        except Exception as e:
            say(nm, "ERR", str(e)[:100])
try:
    StealthyFetcher.fetch("https://www.expedia.fr/", headless=not os.environ.get("HOTELS_HEADFUL"), network_idle=False, timeout=120000, page_action=warm)
except Exception as e:
    say("warm-up run ERR", str(e)[:100])
# 3) other Expedia-group brands (same engine, same listings)
for name, url in [("ebookers.fr", f"https://www.ebookers.fr/Hotel-Search?{Q}"), ("ebookers.com", f"https://www.ebookers.com/Hotel-Search?{Q}"), ("expedia.co.uk", f"https://www.expedia.co.uk/Hotel-Search?{Q}"),
                  ("orbitz.com", f"https://www.orbitz.com/Hotel-Search?{Q}"), ("travelocity.com", f"https://www.travelocity.com/Hotel-Search?{Q}"), ("wotif.com", f"https://www.wotif.com/Hotel-Search?{Q}"),
                  ("hotwire.com", f"https://www.hotwire.com/hotels/"), ("cheaptickets.com", f"https://www.cheaptickets.com/Hotel-Search?{Q}"), ("expedia.de", f"https://www.expedia.de/Hotel-Search?{Q}")]:
    try:
        r = StealthyFetcher.fetch(url, headless=not os.environ.get("HOTELS_HEADFUL"), network_idle=False, timeout=70000, page_action=lambda p: time.sleep(10))
        h = r.html_content or ""
        say("brand", name, r.status, "cards=", h.count("lodging-card-responsive"), "len=", len(h), "title=", (re.findall(r"<title>(.*?)</title>", h, re.S) or [""])[0][:40])
    except Exception as e:
        say("brand", name, "ERR", str(e)[:80])
