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
        k = re.search(r"(\d+)", ch)
        rows.append({"source": "eDreams", "mode": "plane", "depart": stamp(date, dep), "arrive": stamp(date, dep, mins), "minutes": mins, "price": price,
                     "changes": int(k.group(1)) if k and ch != "Direct" else 0, "label": air, "link": link})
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
