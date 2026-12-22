"""eDreams flights (one way): the results page opens straight from a link; cards are read from the page text."""
import re, time
from base import consent, fetch, minutes, norm, num, stamp
from airports import code

PRICE = re.compile(r"^(\d[\d ]*(?:[.,]\d\d)?)\s?€$")
STD = re.compile(r"Prix standard\s*(\d[\d ]*(?:[.,]\d\d)?)\s?€")
HM = re.compile(r"^\d\d:\d\d$")


def parse(text, date, link):
    toks = [t.strip().replace("\xa0", " ").replace("\u202f", " ") for t in text.split("\n") if t.strip()]
    rows = []
    starts = [i for i, t in enumerate(toks) if t == "ALLER"]
    for n, i in enumerate(starts):
        block = toks[i + 1: starts[n + 1] if n + 1 < len(starts) else len(toks)]
        air = next((t.lstrip("· ").strip() for t in block[:3] if t.startswith("·")), "")
        times = [(j, t) for j, t in enumerate(block) if HM.match(t)]
        dur = next((t for t in block if re.match(r"^\d+ h(?: \d+ min)?$|^\d+ min$", t)), None)
        ch = next((t for t in block if t == "Direct" or "corresp" in t), "Direct")
        if len(times) < 2 or not dur:
            continue
        price = None
        for j, t in enumerate(block):
            if PRICE.match(t):
                std = STD.search(" ".join(block[j + 1: j + 4]))
                price = num(std.group(1)) if std else num(PRICE.match(t).group(1)); break
        if not price:
            continue
        mins = minutes(dur); dep = times[0][1]
        airports = [m.group(1) for t in block for m in [re.match(r"^([A-Z]{3}) \S", t)] if m]  # "LYS Lyon, Saint Exup..." -> LYS
        k = re.search(r"(\d+)", ch)
        rows.append({"source": "eDreams", "mode": "plane", "depart": stamp(date, dep), "arrive": stamp(date, dep, mins), "minutes": mins, "price": price,
                     "changes": int(k.group(1)) if k and ch != "Direct" else 0, "label": air, "link": link,
                     "from": (airports[0] if airports else ""), "to": (airports[1] if len(airports) > 1 else "")})
    return rows


def search(origin, dest, date):
    a, b = code(origin), code(dest)
    link = f"https://www.edreams.fr/travel/#results/type=O;dep={date};from={a};to={b};collectionmethod=false;airlinescodes=false;internalSearch=true"
    box = {}

    def act(page):
        time.sleep(14); consent(page); time.sleep(8)
        last = -1
        for _ in range(12):  # results stream in: stop once the card count stops growing
            time.sleep(5)
            n = page.inner_text("body").count("ALLER")
            if n and n == last:
                break
            last = n
        box["text"] = page.inner_text("body")
        try: page.screenshot(path="res_edreams.png", timeout=8000)
        except Exception: pass

    fetch(link, act)
    rows = parse(box.get("text", ""), date, link)
    if not rows:
        raise LookupError(f"eDreams: no flights returned for {a} → {b} on {date}")
    return rows, box.get("text", "")


def _leg(toks, date):
    air = next((t.lstrip("· ").strip() for t in toks[:3] if t.startswith("·")), "")
    times = [t for t in toks if HM.match(t)]
    dur = next((t for t in toks if re.match(r"^\d+ h(?: \d+ min)?$|^\d+ min$", t)), None)
    ch = next((t for t in toks if t == "Direct" or "corresp" in t), "Direct")
    if len(times) < 2 or not dur:
        return None
    k = re.search(r"(\d+)", ch); mins = minutes(dur)
    return {"dep": stamp(date, times[0]), "arr": stamp(date, times[0], mins), "minutes": mins, "stops": int(k.group(1)) if k and ch != "Direct" else 0, "label": air}


def parse_rt(text, out_day, ret_day):
    """Round-trip cards: 'ALLER · airline … RETOUR · airline … price'. Price = the standard (non-Prime) total for one adult."""
    toks = [t.strip().replace("\xa0", " ").replace("\u202f", " ") for t in text.split("\n") if t.strip()]
    starts = [i for i, t in enumerate(toks) if t == "ALLER"]
    rows = []
    for n, i in enumerate(starts):
        block = toks[i + 1: starts[n + 1] if n + 1 < len(starts) else len(toks)]
        if "RETOUR" not in block:
            continue
        r = block.index("RETOUR")
        o, b = _leg(block[:r], out_day), _leg(block[r + 1:], ret_day)
        price = None
        for j in range(r + 1, len(block)):
            if PRICE.match(block[j]):
                std = STD.search(" ".join(block[j + 1: j + 4]))
                price = num(std.group(1)) if std else num(PRICE.match(block[j]).group(1)); break
        if o and b and price:
            rows.append({"total": price, "out": o, "ret": b})
    return rows


def search_rt(origin, dest, out_day, ret_day):
    a, b = code(origin), code(dest)
    link = f"https://www.edreams.fr/travel/#results/type=R;dep={out_day};from={a};to={b};ret={ret_day};collectionmethod=false;airlinescodes=false;internalSearch=true"
    box = {}

    def act(page):
        time.sleep(14); consent(page); time.sleep(8)
        last = -1
        for _ in range(12):
            time.sleep(5)
            n = page.inner_text("body").count("ALLER")
            if n and n == last:
                break
            last = n
        box["text"] = page.inner_text("body")

    fetch(link, act)
    rows = parse_rt(box.get("text", ""), out_day, ret_day)
    for r in rows:
        r["link"] = link
    return rows
