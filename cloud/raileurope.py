"""Rail Europe: open station suggestions, fill the home form's hidden fields, submit; results come as page text (dollars)."""
import datetime, re, time
from base import consent, fetch, minutes, norm, num, stamp

JS = """async ([o, d, date]) => {
  const get = async q => (await (await fetch('/fr/whitelabel_station_suggestions?q='+encodeURIComponent(q)+'&limit=3&ignore_session=1')).json())[0];
  const a = await get(o), b = await get(d); if (!a || !b) return null;
  const inp = document.querySelector("input[name='search[start_station]']"); if (!inp) return 'noform';
  const f = inp.closest('form');
  const set = (n, v) => { const e = f.querySelector("[name='"+n+"']"); if (e) e.value = v; };
  set('search[start_station]', a.name); set('search[start_station_id]', a.id); set('search_start_station_data', JSON.stringify(a));
  set('search[finish_station]', b.name); set('search[finish_station_id]', b.id); set('search_finish_station_data', JSON.stringify(b));
  set('search[departure_date]', date); f.querySelector('[value=oneway]').checked = true;
  HTMLFormElement.prototype.submit.call(f); return [a.name, b.name] }"""
CARD = re.compile(r"(\d\d:\d\d) \| (\d+) \| h \| (\d+) \| min \| (\d\d:\d\d)(.*?)(?=\d\d:\d\d \| \d+ \| h \||$)", re.S)


MONTHS = {"janv": 1, "févr": 2, "mars": 3, "avr": 4, "mai": 5, "juin": 6, "juil": 7, "août": 8, "sept": 9, "oct": 10, "nov": 11, "déc": 12}
STRIP = re.compile(r"(?:lun|mar|mer|jeu|ven|sam|dim)\. (\d{1,2}) (janv|févr|mars|avr|mai|juin|juil|août|sept|oct|nov|déc)\.? \| (\d+(?:[.,]\d+)?) ?\$")
BRAND = re.compile(r"(TGV INOUI|OUIGO|ICE|FRECCIAROSSA|ITALO|Eurostar|Intercités|AVE|Alvia|Renfe)", re.I)


def strip(text, date, link):
    """The 7-day price strip above the results: lowest fare per day, in dollars."""
    ref = datetime.date.fromisoformat(date)
    rows = []
    for m in STRIP.finditer(norm(text)):
        day, mon = int(m.group(1)), MONTHS[m.group(2)]
        for y in (ref.year - 1, ref.year, ref.year + 1):
            try:
                d = datetime.date(y, mon, day)
            except ValueError:
                continue
            if abs((d - ref).days) <= 10:
                rows.append({"source": "Rail Europe", "mode": "strip", "depart": d.isoformat() + "T00:00", "arrive": d.isoformat() + "T00:00", "minutes": 0,
                             "price": num(m.group(3)), "currency": "USD", "changes": 0, "label": "strip", "link": link})
                break
    return rows


def parse(text, date, link):
    rows = []
    for m in CARD.finditer(norm(text)):
        dep, h, mi, arr, rest = m.groups()
        pm = re.search(r"(\d+(?:[.,]\d+)?) ?\$", rest)
        if not pm:
            continue
        n = re.search(r"(\d+) Corresp", rest)
        mins = int(h) * 60 + int(mi)
        rows.append({"source": "Rail Europe", "mode": "train", "depart": stamp(date, dep), "arrive": stamp(date, dep, mins), "minutes": mins,
                     "price": num(pm.group(1)), "currency": "USD", "changes": int(n.group(1)) if n else 0,
                     "label": (BRAND.search(rest).group(1) if BRAND.search(rest) else "Rail Europe"), "link": link})
    return rows


def search(origin, dest, date):
    box = {}

    def act(page):
        time.sleep(8); consent(page, ("Tout accepter", "Accepter", "Accept all")); time.sleep(2)
        def alltext():  # its bot-check page can sit in a frame: read every frame, not only the top one
            out = []
            for f in page.frames:
                try: out.append(f.inner_text("body"))
                except Exception: pass
            return " ".join(out)
        for _ in range(5):  # the check renders late: give it a moment before judging
            if page.locator("input[name='search[start_station]']").count() or re.search(r"Verification Required|Slide right|unusual activity", alltext()):
                break
            time.sleep(3)
        if not page.locator("input[name='search[start_station]']").count() and re.search(r"Verification Required|Slide right|unusual activity", alltext()):
            box["fatal"] = "BLOCKED: Rail Europe shows its slider check to this runner IP (not solved)"; return
        r = page.evaluate(JS, [origin, dest, date])
        if r == "noform":  # slow page or a block page: give it one more chance, then say which
            try: page.wait_for_selector("input[name='search[start_station]']", timeout=30000)
            except Exception: pass
            r = page.evaluate(JS, [origin, dest, date])
        if r == "noform":
            txt = alltext()[:600]
            box["fatal"] = ("BLOCKED: Rail Europe refuses this runner IP" if re.search(r"been blocked|Access denied|are you a person|robot|captcha|Verification Required", txt, re.I)
                            else "Rail Europe: the home page showed no search form (page changed or did not load): " + re.sub(r"\s+", " ", txt)[:120]); return
        if not r:
            box["error"] = "Rail Europe: station not found"; return
        time.sleep(35)
        box["text"] = page.inner_text("body"); box["link"] = page.url

    fetch("https://www.raileurope.com/fr", act)
    if "fatal" in box:
        raise RuntimeError(box["fatal"])
    if "error" in box:
        raise LookupError(box["error"])
    return parse(box.get("text", ""), date, box["link"]) + strip(box.get("text", ""), date, box["link"]), box.get("text", "")
