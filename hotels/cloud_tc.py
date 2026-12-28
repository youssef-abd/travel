"""Why does Trip.com give no hotel list from the runner for one city? python cloud_tc.py <city> : opens the list page like tripcom.search and logs every
trip.com XHR (status, size, start of body), the visible text and a screenshot after 8 s and 30 s. Diagnosis only, never clicks anything."""
import os, re, sys, time
from scrapling.fetchers import StealthyFetcher
import tripcom

city = sys.argv[1]; tag = "res_tc_" + re.sub(r"\W+", "_", city); log = []; resp = []; bodies = []


def say(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); log.append(s)


def snap(page, label):
    try:
        text = re.sub(r"\s+", " ", page.evaluate("() => document.body ? document.body.innerText : ''"))[:600]
    except Exception:
        text = "?"
    say(f"[{label}] url={page.url[:130]} title={page.title()!r}"); say(f"[{label}] text={text!r}")
    try:
        page.screenshot(path=f"{tag}_{label}.png", timeout=10000)
    except Exception as e:
        say("screenshot failed", str(e)[:60])


def act(page):
    def on(r):
        try:
            if r.request.resource_type in ("xhr", "fetch") and "trip.com" in r.url:
                b = ""
                try:
                    b = r.text()
                except Exception:
                    pass
                resp.append((r.request.method, r.status, len(b), r.url.split("?")[0][-70:], b[:110].replace("\n", " ")))
                if re.search(r"fetchHotelList|fetchDynamicRefreshList", r.url):
                    bodies.append((r.url.split("?")[0][-40:], b))
        except Exception:
            pass
    page.on("response", on); time.sleep(8); snap(page, "a8s"); time.sleep(22); snap(page, "b30s")
    for _ in range(3):
        try:
            page.mouse.wheel(0, 1500); time.sleep(3)
        except Exception:
            pass
    snap(page, "c_scrolled")


cid, cname = tripcom.city_id(city); say("city id", cid, cname)
url = f"https://fr.trip.com/hotels/list?city={cid}&cityName={cname}&checkin=2027-06-10&checkout=2027-06-12&adult=2&children=0&crn=1&curr=EUR&locale=fr-FR"
try:
    r = StealthyFetcher.fetch(url, headless=not os.environ.get("HOTELS_HEADFUL"), network_idle=False, solve_cloudflare=False, timeout=120000, page_action=act)
    say("fetch status", r.status)
except Exception as e:
    say("FETCH ERROR", type(e).__name__, str(e)[:200])
for x in resp:
    say("RESP", x)
import json
for i, (u, b) in enumerate(bodies):
    open(f"{tag}_body{i}.json", "w", encoding="utf-8").write(b)
    try:
        hl = json.loads(b)["data"]["hotelList"]
        got = sum(1 for h in hl if (((h.get("roomInfo") or [{}])[0].get("priceInfo") or {}).get("price")))
        hid = sum(1 for h in hl if (((h.get("roomInfo") or [{}])[0].get("priceInfo") or {}).get("isHiddenPrice")))
        say("BODY", i, u, len(b), "hotels", len(hl), "with price", got, "hidden", hid, "first keys", sorted(hl[0].keys())[:8] if hl else "-")
    except Exception as e:
        say("BODY", i, u, len(b), "not a hotel list:", str(e)[:80])
rows = tripcom.parse([b for _, b in bodies], "2027-06-10", "2027-06-12", 2, 2)
say("PARSE rows:", len(rows), [(r["name"], r["price_total"]) for r in rows[:3]])
open(f"{tag}.txt", "w", encoding="utf-8").write("\n".join(log))
