"""Why does Trip.com give no prices from the runner for a small town? python cloud_tc.py <city> with VARIANT=base|long|reload (env).
Opens the list page like tripcom.search, records every list / price-refresh answer with its time, and prints how many priced hotels tripcom.parse reads at each moment.
base = the current adapter timing; long = keep scrolling for 75 s; reload = if nothing is priced after 30 s, reload the page once. Diagnosis only, never clicks anything."""
import json, os, re, sys, time
from scrapling.fetchers import StealthyFetcher
import tripcom

city = sys.argv[1]; variant = os.environ.get("VARIANT", "base"); tag = f"res_tc_{re.sub(r'\W+', '_', city)}_{variant}"; log = []; bodies = []; t0 = [time.time()]


def say(*a):
    s = f"[{time.time() - t0[0]:5.1f}s] " + " ".join(str(x) for x in a); print(s, flush=True); log.append(s)


def priced():
    return len(tripcom.parse([b for _, _, b, _ in bodies], "2027-06-10", "2027-06-12", 2, 2))


def hotels():
    n = 0
    for _, _, b, _ in bodies:
        try:
            n = max(n, len(json.loads(b)["data"]["hotelList"]))
        except Exception:
            pass
    return n


def act(page):
    def on(r):
        try:
            if r.request.resource_type in ("xhr", "fetch") and re.search(r"fetchHotelList|fetchDynamicRefreshList", r.url):
                b = ""
                try:
                    b = r.text()
                except Exception:
                    pass
                kind = "list" if "fetchHotelList" in r.url else "refresh"
                bodies.append((kind, round(time.time() - t0[0], 1), b, (r.request.post_data or "")[:240]))
                say("ANSWER", kind, len(b), "bytes; priced hotels so far:", priced(), "| listed:", hotels())
                if os.environ.get("DUMP") and len(bodies) <= 7:
                    if kind == "refresh":
                        say("REFRESH-BODY", b[:900].replace("\n", " "))
                        say("REFRESH-REQ", (r.request.post_data or "")[:700])
                    else:
                        try:
                            h0 = json.loads(b)["data"]["hotelList"][0]
                            say("LIST-HOTEL0-roomInfo", json.dumps(h0.get("roomInfo"), ensure_ascii=False)[:700])
                        except Exception as e:
                            say("LIST-HOTEL0 error", e)
        except Exception:
            pass
    page.on("response", on); t0[0] = time.time()
    if variant == "base":
        time.sleep(8); time.sleep(22)
        for _ in range(3):
            page.mouse.wheel(0, 1500); time.sleep(3)
    elif variant == "long":
        while time.time() - t0[0] < 75:
            time.sleep(5)
            try:
                page.mouse.wheel(0, 1200)
            except Exception:
                pass
    elif variant == "reload":
        while time.time() - t0[0] < 30 and not priced():
            time.sleep(3)
        say("before reload: priced", priced(), "listed", hotels())
        if not priced():
            page.reload(); say("reloaded")
            end = time.time() + 40
            while time.time() < end and not priced():
                time.sleep(3)
    try:
        say("PAGE title:", page.title()[:80], "| url:", page.url[:140])
        say("PAGE text:", re.sub(r"\s+", " ", page.inner_text("body"))[:400])
    except Exception as e:
        say("PAGE read error", type(e).__name__)
    say("END priced", priced(), "listed", hotels())
    try:
        page.screenshot(path=f"{tag}.png", timeout=10000)
    except Exception:
        pass


cid, cname = tripcom.city_id(city); say("city id", cid, cname)
url = f"https://fr.trip.com/hotels/list?city={cid}&cityName={cname}&checkin=2027-06-10&checkout=2027-06-12&adult=2&children=0&crn=1&curr=EUR&locale=fr-FR"
try:
    r = StealthyFetcher.fetch(url, headless=not os.environ.get("HOTELS_HEADFUL"), network_idle=False, solve_cloudflare=False, timeout=150000, page_action=act)
    say("fetch status", r.status)
except Exception as e:
    say("FETCH ERROR", type(e).__name__, str(e)[:200])
for kind, t, b, post in bodies[:3]:
    say("REQUEST", kind, post)
say("RESULT", variant, city, "priced", priced(), "listed", hotels())
open(f"{tag}.txt", "w", encoding="utf-8").write("\n".join(log))
