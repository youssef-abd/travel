"""TrainPal (fr.mytrainpal.com, Trip.com group). A deep link /train-tickets?... makes the page call searchListForWeb + searchListLoadFullForWeb
(JSON with every train and price); scrolling the list asks for the next pages. Its slider puzzle is NEVER solved: if it shows, we stop (BLOCKED)."""
import datetime, json, os, re, time, unicodedata, urllib.parse as up
from base import consent, fetch

HOME = "https://fr.mytrainpal.com/"


def link(a, b, date):
    def st(k, s):
        return f"{k}[CountryCode]={s['countryCode']}&{k}[TranslatedName]={s['name']}&{k}[LocationCode]={s['code']}&{k}[LocationType]=1&{k}[Ename]={s['name']}"
    q = (st("fromStationDetail", a) + "&" + st("toStationDetail", b) + f"&outwardDate={date}T00:00:00&outwardTimeType=0&inwardDate=&inwardTimeType=0"
         "&passengers[Child]=0&passengers[Adult]=1&passengers[Senior]=0&passengers[Infant]=0&passengers[Youth]=0&tripTab=train&tripType=single&useUserPassenger=1&isEurostar=0&fromSource=homePage&businessType=eu_train")
    return HOME + "train-tickets?" + up.quote(q, safe="=&[]():")


def parse(solutions, lnk):
    rows, seen = [], set()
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
            n = (t.get("displayName") or t.get("name") or "").split(" ")[0]  # "FRECCIAROSSA 1000 TVT" -> "Frecciarossa"
            n = n.capitalize() if n.isupper() and len(n) > 5 else n
            if n and n not in brands:
                brands.append(n)
        mode = "bus" if any(t.get("transportType") == "bus" for t in s.get("transports", [])) else "train"
        key = (dep, arr, float(p), tuple(brands))
        if key in seen:
            continue  # the site lists some trains twice
        seen.add(key)
        rows.append({"source": "TrainPal", "mode": mode, "depart": dep, "arrive": arr, "minutes": mins, "price": float(p),
                     "changes": int(s.get("changeQuantity") or 0), "label": " + ".join(brands) or "TrainPal", "link": lnk})
    return rows


def fold(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower().strip()) if unicodedata.category(c) != "Mn")


def ids(name):
    """City name -> station entry from cloud/trainpal_ids.json (captured once from the home page's autocomplete).
    Typing in the page before searching makes TrainPal's risk check show its slider puzzle, so the results link is opened directly."""
    d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "trainpal_ids.json"), encoding="utf-8"))
    x = d.get(fold(name))
    if not x:
        raise LookupError(f"TrainPal: no station code for '{name}' (add it to cloud/trainpal_ids.json)")
    return x


def search(origin, dest, date):
    a, b = ids(origin), ids(dest)
    lnk = link(a, b, date)
    box = {"lists": {}}

    def on_resp(r):
        if "restapi/soa2" in r.url and "searchList" in r.url and "Recommend" not in r.url:
            try:
                j = json.loads(r.text()); d = j.get("data") or {}
                print("TP call", r.url.split("soa2/")[-1].split("?")[0], len(d.get("solutionList") or []), "down", d.get("canPageDown"), "post", (r.request.post_data or "")[-160:].replace("\n", " "), flush=True)
                for s in d.get("solutionList") or []:
                    box["lists"][s["solutionId"]] = s
                if "canPageDown" in d:
                    box["more"] = d.get("canPageDown")
                if "searchListLoadFullForWeb" in r.url and d.get("isContinue") is False:
                    box["full_done"] = True  # the site polls this call until its list is complete
            except Exception:
                pass

    def act(page):
        page.on("response", on_resp)
        time.sleep(14); consent(page, ("Accepter",))
        try: shown = page.get_by_text("puzzle").first.is_visible(timeout=1500)  # the same text sits hidden in the footer of every page
        except Exception: shown = False
        if shown:
            box["error"] = "BLOCKED: TrainPal shows its slider puzzle (bot check), not clicked through"; return
        def wait_full():
            for _ in range(40):  # wait for the complete list (not only the first batch)
                if box.get("full_done"):
                    return
                time.sleep(1)
        wait_full()
        if not box["lists"]:  # the page sometimes never starts its search: stop if the puzzle is showing, else reload the link once
            try: shown = page.get_by_text("puzzle").first.is_visible(timeout=1500)
            except Exception: shown = False
            if shown:
                box["error"] = "BLOCKED: TrainPal shows its slider puzzle (bot check), not clicked through"; return
            page.goto(lnk, wait_until="domcontentloaded"); time.sleep(10); wait_full()
        idle = 0
        for _ in range(14):  # the list asks for further pages as it is scrolled; keep going while the site says there is more, stop after 3 quiet rounds
            n = len(box["lists"])
            page.mouse.move(700, 600)
            for _ in range(6):
                page.mouse.wheel(0, 2500); time.sleep(0.5)
            try: page.evaluate("() => { window.scrollTo(0, document.body.scrollHeight); document.querySelectorAll('*').forEach(e => { if (e.scrollHeight > e.clientHeight + 200 && getComputedStyle(e).overflowY !== 'visible') e.scrollTop = e.scrollHeight }) }")
            except Exception: pass
            time.sleep(4)
            print("TP round", len(box["lists"]), "more", box.get("more"), flush=True)
            idle = idle + 1 if len(box["lists"]) == n else 0
            if idle >= 3 or (idle >= 1 and box.get("more") is False):
                break
        box["text"] = "A " + json.dumps(a, ensure_ascii=False) + " B " + json.dumps(b, ensure_ascii=False) + "\nURL " + page.url + "\n" + page.inner_text("body")
        try: page.screenshot(path="res_trainpal.png", timeout=8000)
        except Exception: pass

    fetch(lnk, act)
    if "error" in box:
        raise RuntimeError(box["error"])
    rows = parse(sorted(box["lists"].values(), key=lambda s: s["departureDateTime"]), lnk)
    if not rows:
        raise LookupError(f"TrainPal: no trains returned for {origin} → {dest} on {date}")
    return rows, box.get("text", "")
