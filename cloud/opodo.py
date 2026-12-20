"""Opodo and Go Voyages (same engine). Place ids from the open autocomplete, then the results page opens straight from a link."""
import json, re, time
from base import consent, fetch, minutes, norm, num, stamp

JS = """async ([q, kind]) => { const r = await fetch('/frontend-home/service/geo/itinerary/autocomplete;searchWord='+encodeURIComponent(q)+';departureOrArrival='+kind+';addSearchByCountry=true;addSearchByRegion=true;product=TRAIN'); const j = await r.json(); const x = j[0]; if (!x) return null;
  const sts = (x.relatedLocations || []).filter(l => l.type === 'TRAIN_STATION'); const st = sts[0];
  return {id: x.type === 'TRAIN_STATION' ? x.geoNodeId : (st ? st.geoNodeId : x.geoNodeId), city: x.type === 'CITY' ? x.geoNodeId : null, n: sts.length, name: x.name} }"""
CARD = re.compile(r"(\d\d:\d\d) \| (\d+ h(?: \d+ min)?|\d+ min) \| ([^|]*?(?:corresp|Direct)[^|]*?) \| (\d\d:\d\d)(.*?)(?=ALLER|$)", re.S)


def parse(text, date, label, link):
    rows = []
    for m in CARD.finditer(norm(text)):
        dep, dur, ch, arr, rest = m.groups()
        pm = re.search(r"Prix non réduit \| ([\d .,]+) €", rest) or re.search(r"([\d .,]+) €", rest)
        if not pm:
            continue
        n = re.search(r"(\d+) corresp", ch)
        mins = minutes(dur)
        rows.append({"source": label, "mode": "train", "depart": stamp(date, dep), "arrive": stamp(date, dep, mins), "minutes": mins,
                     "price": num(pm.group(1)), "changes": int(n.group(1)) if n else 0, "label": label, "link": link})
    return rows


def search(origin, dest, date, domain="www.opodo.fr", label="Opodo"):
    box = {}

    def act(page):
        time.sleep(6); consent(page); time.sleep(1)
        a = page.evaluate(JS, [origin, "DEPARTURE"]); b = page.evaluate(JS, [dest, "ARRIVAL"])
        if not a or not b:
            box["error"] = f"{label}: no station for '{origin if not a else dest}'"; return
        # a city with several stations (Paris, Lyon...): try the whole city first, then fall back to the first station
        tries = [(a["city"] if a.get("n", 0) > 1 and a.get("city") else a["id"], b["city"] if b.get("n", 0) > 1 and b.get("city") else b["id"])]
        if tries[0] != (a["id"], b["id"]):
            tries.append((a["id"], b["id"]))
        for fa, fb in tries:
            link = f"https://{domain}/travel/trains/?step=departure#results/type=O;from={fa};to={fb};dep={date};adults=1;adultAges=30;buyPath=HOME_RAIL_TAB;internalSearch=true;trainSearch=true"
            box["link"] = link
            page.goto(link, wait_until="domcontentloaded"); time.sleep(8); consent(page); time.sleep(25)
            box["text"] = "IDS " + json.dumps([a, b], ensure_ascii=False) + "\nTRY " + f"{fa}>{fb}" + "\nURL " + page.url + "\n" + page.inner_text("body")
            try: page.screenshot(path="res_" + label.replace(" ", "").lower() + ".png", timeout=8000)
            except Exception: pass
            if parse(box["text"], date, label, link):
                break

    fetch(f"https://{domain}/trains/", act)
    if "error" in box:
        raise LookupError(box["error"])
    rows = parse(box.get("text", ""), date, label, box["link"])
    if not rows:
        raise LookupError(f"{label}: no trains returned for {origin} → {dest} on {date} (it may not sell this route)")
    return rows, box.get("text", "")
