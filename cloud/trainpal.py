"""TrainPal (fr.mytrainpal.com, Trip.com group). The page's own JSON calls carry the trains:
station codes from queryStations (typed into the From/To boxes), then a deep link /train-tickets?... returns searchListForWeb +
searchListLoadFullForWeb, and scrolling the list asks for the next pages. Its slider puzzle is NEVER solved: if it shows, we stop (BLOCKED)."""
import datetime, json, re, time, urllib.parse as up
from base import consent, fetch

HOME = "https://fr.mytrainpal.com/"


def link(a, b, date):
    def st(k, s):
        return f"{k}[CountryCode]={s['countryCode']}&{k}[TranslatedName]={s['name']}&{k}[LocationCode]={s['code']}&{k}[LocationType]=1&{k}[Ename]={s['name']}"
    q = (st("fromStationDetail", a) + "&" + st("toStationDetail", b) + f"&outwardDate={date}T00:00:00&outwardTimeType=0&inwardDate=&inwardTimeType=0"
         "&passengers[Child]=0&passengers[Adult]=1&passengers[Senior]=0&passengers[Infant]=0&passengers[Youth]=0&tripTab=train&tripType=single&useUserPassenger=1&isEurostar=0&fromSource=homePage&businessType=eu_train")
    return HOME + "train-tickets?" + up.quote(q, safe="=&[]():")


def parse(solutions, lnk):
    rows = []
    for s in solutions:
        f = s.get("cheapestFarePackage") or {}
        p = (f.get("discountTotalPrice") or f.get("originTotalPrice") or {}).get("price")
        if not p or not s.get("isEnabled", True) or s.get("journeyType") == "Bus":
            continue
        dep = s["departureDateTime"].replace(" ", "T")[:16]; arr = s["arrivalDateTime"].replace(" ", "T")[:16]
        mins = int((datetime.datetime.fromisoformat(arr) - datetime.datetime.fromisoformat(dep)).total_seconds() // 60)
        tr = [t for t in s.get("transports", []) if t.get("transportType") in ("train", None)]
        brands = []
        for t in tr:
            n = t.get("displayName") or t.get("name") or ""
            if n and n not in brands:
                brands.append(n)
        mode = "bus" if any(t.get("transportType") == "bus" for t in s.get("transports", [])) else "train"
        rows.append({"source": "TrainPal", "mode": mode, "depart": dep, "arrive": arr, "minutes": mins, "price": float(p),
                     "changes": int(s.get("changeQuantity") or 0), "label": " + ".join(brands) or "TrainPal", "link": lnk})
    return rows


def search(origin, dest, date):
    box = {"lists": {}, "st": {}, "hot": [], "link": HOME}

    def on_resp(r):
        u = r.url
        if "restapi/soa2" not in u:
            return
        try:
            if "queryStations" in u:
                kw = json.loads(r.request.post_data or "{}").get("keyword", "")
                box["st"][kw.lower()] = json.loads(r.text()).get("locationFullInfos") or []
            elif "getRecommendStations" in u:  # big cities are filtered locally from this list, no queryStations call
                for cs in json.loads(r.text()).get("data", {}).get("countryHotStations", []):
                    box["hot"] += cs.get("hotStations", [])
            elif "searchList" in u and "Recommend" not in u:
                print("TP call", u.split("soa2/")[-1].split("?")[0], flush=True)
                j = json.loads(r.text()); d = j.get("data") or {}
                print("TP head", (j.get("head") or {}).get("code"), len(d.get("solutionList") or []), flush=True)
                for s in d.get("solutionList") or []:
                    box["lists"][s["solutionId"]] = s
                if "canPageDown" in d:
                    box["more"] = d.get("canPageDown")
        except Exception:
            pass

    def station(page, sel, name):
        page.locator(sel).click(timeout=6000); time.sleep(1)
        page.keyboard.press("Control+A"); page.keyboard.press("Delete")
        box["st"].clear()
        page.keyboard.type(name, delay=170)
        for _ in range(20):  # wait up to 10 s for the debounced autocomplete call
            time.sleep(0.5)
            if any(name.lower().startswith(k) and len(k) >= min(3, len(name)) for k in box["st"]) or any(x["name"].lower().startswith(name.lower()) for x in box["hot"]):
                break
        time.sleep(1)
        low = name.lower()  # the site debounces: the last call may carry only a prefix of what was typed
        kws = [k for k in box["st"] if k and low.startswith(k)]
        found = box["st"][max(kws, key=len)] if kws else []
        if not found:
            found = [x for x in box["hot"] if x["name"].lower().startswith(low)]
        if not found:
            print("TP stations seen", list(box["st"]), len(box["hot"]), flush=True)
            raise LookupError(f"TrainPal: no station for '{name}'")
        pick = next((x for x in found if x.get("type") == 0 and x["name"].lower().startswith(low[:3])), found[0])  # 'Toutes les gares' entry first
        page.keyboard.press("Escape")
        return {"code": pick["code"], "name": pick["name"], "countryCode": pick.get("countryCode", "FR")}

    def act(page):
        page.on("response", on_resp)
        time.sleep(6); consent(page, ("Accepter",)); time.sleep(1)
        a = station(page, "#tpl-search-fromStation", origin)
        b = station(page, "#tpl-search-toStation", dest)
        lnk = link(a, b, date); box["link"] = lnk
        page.goto(lnk, wait_until="domcontentloaded"); time.sleep(14)
        consent(page, ("Accepter",))
        txt = page.inner_text("body")
        try: page.screenshot(path="res_trainpal.png", timeout=8000)
        except Exception: pass
        shown = False
        try: shown = page.get_by_text("puzzle").first.is_visible(timeout=1500)  # the same text sits hidden in the footer of every page
        except Exception: pass
        if shown:
            box["error"] = "BLOCKED: TrainPal shows its slider puzzle (bot check), not clicked through"; return
        # the list loads further pages as it is scrolled: scroll until nothing new arrives (cap 10 rounds)
        for _ in range(10):
            n = len(box["lists"])
            page.mouse.move(700, 600)
            for _ in range(6):
                page.mouse.wheel(0, 2500); time.sleep(0.5)
            time.sleep(3)
            if len(box["lists"]) == n and box.get("more") is not True:
                break
            if len(box["lists"]) == n:
                break
        box["text"] = "A " + json.dumps(a, ensure_ascii=False) + " B " + json.dumps(b, ensure_ascii=False) + "\nURL " + page.url + "\n" + txt
        try: page.screenshot(path="res_trainpal.png", timeout=8000)
        except Exception: pass

    fetch(HOME, act)
    if "error" in box:
        raise RuntimeError(box["error"])
    rows = parse(sorted(box["lists"].values(), key=lambda s: s["departureDateTime"]), box["link"])
    if not rows:
        raise LookupError(f"TrainPal: no trains returned for {origin} → {dest} on {date}")
    return rows, box.get("text", "")
