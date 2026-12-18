"""Omio: city suggestions never open from a datacenter IP, so the home form's hidden fields are filled with known place ids and submitted."""
import datetime, re, time
from base import consent, fetch, norm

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
        time.sleep(40)
        pg = page.context.pages[-1]
        box["link"] = pg.url; box["text"] = pg.inner_text("body")

    fetch("https://www.omio.fr/", act)
    text = "URL " + box.get("link", "") + "\n" + box.get("text", "")
    return parse(box.get("text", ""), date, box.get("link", "")), text


def parse(text, date, link):
    return []
