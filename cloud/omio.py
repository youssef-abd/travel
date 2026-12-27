"""Omio: city suggestions never open from a datacenter IP, so the home form's hidden fields are filled with known place ids and submitted."""
import datetime, re, time
from base import consent, fetch, norm, num, stamp

import json, os, unicodedata
IDS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "omio_ids.json"), encoding="utf-8"))  # name -> Omio place id (captured once on the PC; Omio's suggestion box does not open from cloud IPs)


def _key(name):
    return re.sub(r"[^a-z ]", "", unicodedata.normalize("NFD", name.lower().split(",")[0]).encode("ascii", "ignore").decode()).strip()


def search(origin, dest, date):
    o, d = IDS.get(_key(origin)), IDS.get(_key(dest))
    if not o or not d:
        raise LookupError(f"Omio: no place id for '{origin if not o else dest}' yet (I know {len(IDS)} European city names)")
    box = {}

    def act(page):
        time.sleep(5); consent(page); time.sleep(1)
        try:
            page.wait_for_selector("input[name=departure_fk]", state="attached", timeout=40000)  # the form can render late from a datacenter IP
        except Exception:
            if re.search(r"been blocked|Access denied|are you a person|robot", page.inner_text("body")[:600], re.I):
                raise RuntimeError("BLOCKED: Omio's Cloudflare refuses this runner IP")
            raise
        args = [o, d, datetime.date.fromisoformat(date).strftime("%d/%m/%Y")]
        FILL = """([o, d, date]) => { const q = n => document.querySelector('input[name=' + n + ']'); const f = q('departure_fk').form;
          q('departure_fk').value = o; q('arrival_fk').value = d; q('departure_date').value = date;
          const t = q('travel_mode'); if (t) t.value = 'train';
          return q('departure_fk').value === o && q('arrival_fk').value === d && q('departure_date').value === date }"""
        # the page can rebuild its hidden fields after hydration (2 of 3 runs sent "missing_param departure_fk"): fill, read back, only then submit
        ok = False
        for _ in range(5):
            try:
                ok = page.evaluate(FILL, args)
            except Exception:
                ok = False
            if ok:
                time.sleep(2)  # let any late re-render run, then check the values are still there
                try:
                    ok = page.evaluate(FILL, args)
                except Exception:
                    ok = False
            if ok:
                break
            time.sleep(3)
        if not ok:
            raise RuntimeError("Omio form fields did not keep their values (page still hydrating)")
        page.evaluate("() => HTMLFormElement.prototype.submit.call(document.querySelector('input[name=departure_fk]').form)")
        time.sleep(12)
        pg = page.context.pages[-1]
        cnt = lambda: len(re.findall(r"\d\d:\d\d \| \d+ \| h", norm(pg.inner_text("body"))))
        for _ in range(30):  # results can take well over 40 s from a datacenter: wait for the first trip card, up to ~2.5 min
            try:
                if cnt():
                    break
            except Exception:
                pass
            time.sleep(5)
        last = cnt()
        for _ in range(6):
            try: pg.get_by_text(re.compile(r"Afficher les trains")).last.click(timeout=3000)
            except Exception: break
            time.sleep(5)
            if cnt() <= last:
                break
            last = cnt()
        box["link"] = pg.url; box["text"] = pg.inner_text("body")

    for attempt in range(3):  # Omio sometimes answers "Une erreur s'est produite, veuillez effectuer une nouvelle recherche": one more try
        box.clear()
        try:
            fetch("https://www.omio.fr/", act)
        except Exception as e:
            box["text"] = "error: " + str(e)[:200]
            if attempt < 2:
                continue
        text = "URL " + box.get("link", "") + "\n" + box.get("text", "")
        rows = parse(box.get("text", ""), date, box.get("link", ""))
        if rows:
            break
    if not rows:
        raise RuntimeError("Omio showed no trips (" + norm(box.get("text", ""))[:230].replace("|", " ") + ")")
    return rows, text


CARD = re.compile(r"(\d\d:\d\d) \| (\d+) \| h \| (\d+) \| min \| (\d\d:\d\d)(.*?)(?=\d\d:\d\d \| \d+ \| h \||Afficher les trains|$)", re.S)


def parse(text, date, link):
    rows = []
    for m in CARD.finditer(norm(text)):
        dep, h, mi, arr, rest = m.groups()
        pm = re.search(r"(\d+(?:[.,]\d+)?) €", rest)
        if not pm:
            continue
        ch = re.search(r"(\d+) correspondance", rest)
        mins = int(h) * 60 + int(mi)
        rows.append({"source": "Omio", "mode": "train", "depart": stamp(date, dep), "arrive": stamp(date, dep, mins), "minutes": mins,
                     "price": num(pm.group(1)), "changes": int(ch.group(1)) if ch else 0, "label": "Omio", "link": link})
    return rows
