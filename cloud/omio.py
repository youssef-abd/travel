"""Omio: city suggestions never open from a datacenter IP, so the home form's hidden fields are filled with known place ids and submitted."""
import datetime, re, time
from base import consent, fetch, norm, num, stamp

IDS = {"lyon": "363788", "barcelona": "475131", "barcelone": "475131", "paris": "320756", "milan": "338368", "milano": "338368", "milan": "338368"}


def search(origin, dest, date):
    o, d = IDS.get(origin.strip().lower()), IDS.get(dest.strip().lower())
    if not o or not d:
        raise LookupError("Omio: only cities in my id list work (" + ", ".join(sorted(set(IDS))) + ")")
    box = {}

    def act(page):
        time.sleep(5); consent(page); time.sleep(1)
        page.evaluate("""([o, d, date]) => { const f = document.querySelector('input[name=departure_fk]').form;
          f.querySelector('input[name=departure_fk]').value = o; f.querySelector('input[name=arrival_fk]').value = d;
          f.querySelector('input[name=departure_date]').value = date; const t = f.querySelector('input[name=travel_mode]'); if (t) t.value = 'train';
          HTMLFormElement.prototype.submit.call(f) }""", [o, d, datetime.date.fromisoformat(date).strftime("%d/%m/%Y")])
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

    for attempt in range(2):  # Omio sometimes answers "Une erreur s'est produite, veuillez effectuer une nouvelle recherche": one more try
        box.clear()
        fetch("https://www.omio.fr/", act)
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
