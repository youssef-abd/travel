"""Skyscanner flights (one way): the results page opens straight from a link; each 'Options de vol' card is read from the page text."""
import re, time
from base import consent, fetch, norm, num, stamp
from airports import code

CARD = re.compile(r"Options de vol \d+ : Montant total : ([\d  ]+(?:,\d\d)?) €\.\s*\|\s*Vol (?:aller )?opéré par ([^|]+?)\.?\s*\|\s*Départ pour [^|]*? à (\d\d:\d\d) depuis [^|]*?\. Arrivée à (\d\d:\d\d)\.\s*\|\s*Vol (direct|non direct) d.une durée de ([^|]*?)\.?\s*\|")


def short(air):
    names = [re.sub(r"\s+(Airlines?|Airways|Air Lines)$", "", x.strip()) for x in re.split(r",| et ", air) if x.strip()]
    return " + ".join(names[:2])


def parse(text, date, link):
    rows, seen = [], set()
    for m in CARD.finditer(norm(text)):
        price, air, dep, arr, kind, d = m.groups()
        h = re.search(r"(\d+)\s*heure", d); mi = re.search(r"(\d+)\s*minute", d)
        mins = (int(h.group(1)) if h else 0) * 60 + (int(mi.group(1)) if mi else 0)
        esc = re.search(r"avec (\d+|une) escale", d)
        key = (dep, arr, price, air)
        if key in seen or not mins:
            continue
        seen.add(key)
        rows.append({"source": "Skyscanner", "mode": "plane", "depart": stamp(date, dep), "arrive": stamp(date, dep, mins), "minutes": mins, "price": num(price),
                     "changes": 0 if kind == "direct" else (1 if not esc or esc.group(1) == "une" else int(esc.group(1))), "label": short(air), "link": link})
    return rows


def search(origin, dest, date):
    a, b = code(origin), code(dest)
    link = f"https://www.skyscanner.fr/transport/vols/{a.lower()}/{b.lower()}/{date[2:4]}{date[5:7]}{date[8:10]}/?adultsv2=1&currency=EUR&rtn=0"
    box = {"texts": []}

    def act(page):
        time.sleep(14); consent(page); time.sleep(6)
        for _ in range(12):  # wait for the first cards
            if "Montant total" in page.inner_text("body"):
                break
            time.sleep(5)
        time.sleep(6)
        for _ in range(4):  # the list is lazy: scroll a little so more cards render, read after each step
            box["texts"].append(page.inner_text("body"))
            page.mouse.wheel(0, 900); time.sleep(3)
        box["texts"].append(page.inner_text("body"))
        try: page.screenshot(path="res_skyscanner.png", timeout=8000)
        except Exception: pass

    fetch(link, act)
    rows, seen = [], set()
    for t in box["texts"]:
        for r in parse(t, date, link):
            k = (r["depart"], r["arrive"], r["price"], r["label"])
            if k not in seen:
                seen.add(k); rows.append(r)
    if not rows and any(re.search(r"Are you a person or a robot|are you a human", t, re.I) for t in box["texts"]):
        raise RuntimeError("BLOCKED: Skyscanner shows its 'Are you a person or a robot?' check to this runner IP (not solved)")
    if not rows:
        open("res_skyscanner.txt", "w", encoding="utf-8").write("\n=====\n".join(t[:9000] for t in box["texts"][:2]))  # debug sample for the artifact
        raise LookupError(f"Skyscanner: no flights returned for {a} → {b} on {date}")
    return rows, "\n".join(box["texts"][-1:])
