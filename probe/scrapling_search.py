"""Real searches through Scrapling's stealth browser: Omio, SNCF Connect, DB (future date), Ouigo price calendar."""
import datetime, json, re, sys, time
from scrapling.fetchers import StealthyFetcher

D = datetime.date.today() + datetime.timedelta(days=21)
EUR = re.compile(r"\d+[,.]?\d*\s?€|€\s?\d+")
OUT = {}
import traceback


def shot(page, name):
    try: page.screenshot(path=f"res_{name}.png", timeout=10000)
    except Exception as e: print("shot fail", name, str(e)[:60], flush=True)


def guard(name, fn):
    def run(page):
        try:
            fn(page)
        except Exception:
            print(name, "ACTION ERROR", traceback.format_exc()[-600:], flush=True)
        shot(page, name)
        try: OUT[name + "_pages"] = [p.url[:90] for p in page.context.pages]
        except Exception: pass
    return run



def accept(page):
    for t in ("Tout accepter", "Accepter et fermer", "Accepter", "Agree and close", "Accept all", "Alle akzeptieren", "OK"):
        try:
            b = page.get_by_role("button", name=t).first
            if b.is_visible(timeout=800):
                b.click(timeout=2000)
                return
        except Exception:
            pass


def pick(page, sel_opts, text):
    time.sleep(5)
    opts = page.locator(sel_opts)
    print("  options", opts.count(), [opts.nth(i).inner_text()[:20].replace("\n", " ") for i in range(min(opts.count(), 4))], flush=True)
    for i in range(opts.count()):
        o = opts.nth(i)
        try:
            if o.is_visible() and o.inner_text().strip().lower().startswith(text.lower()):
                o.click(force=True)
                return True
        except Exception:
            pass
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    return False


OMIO_IDS = {"lyon": "363788", "barcelona": "475131", "paris": "320756", "milan": "338368"}


def omio(page):
    """Fill Omio's hidden search fields directly (its city suggestions do not open from a datacenter IP) and submit the form."""
    time.sleep(4); accept(page); time.sleep(1)
    n = page.evaluate("""([o, d, date]) => {
      const f = document.querySelector('input[name=departure_fk]').form;
      f.querySelector('input[name=departure_fk]').value = o;
      f.querySelector('input[name=arrival_fk]').value = d;
      f.querySelector('input[name=departure_date]').value = date;
      const t = f.querySelector('input[name=travel_mode]'); if (t) t.value = 'train';
      HTMLFormElement.prototype.submit.call(f);
      return f.action;
    }""", [OMIO_IDS["lyon"], OMIO_IDS["barcelona"], D.strftime("%d/%m/%Y")])
    print("  omio form action", n, flush=True)
    time.sleep(35)
    pg = page.context.pages[-1]
    OUT["omio_url"] = pg.url[:120]
    OUT["omio_euros"] = EUR.findall(pg.inner_text("body"))[:6]


def sncf(page):
    time.sleep(4); accept(page); time.sleep(1)
    page.locator('[role=tab]:has-text("Trains")').first.click(force=True); time.sleep(2)
    inp = page.locator("input:visible")
    inp.nth(0).click(force=True); page.keyboard.type("Lyon", delay=120)
    pick(page, '[role=option], [role=listbox] li, li[class*=uggest]', "Lyon Part-Dieu")
    time.sleep(1.5)
    inp = page.locator("input:visible")
    inp.nth(1).click(force=True); page.keyboard.type("Paris Gare de Lyon", delay=120)
    pick(page, '[role=option], [role=listbox] li, li[class*=uggest]', "Paris Gare de Lyon")
    time.sleep(1.5)
    page.get_by_role("button", name=re.compile("Rechercher", re.I)).last.click(force=True, timeout=8000)
    time.sleep(30)
    OUT["sncf_url"] = page.url


def ouigo(page):
    cal = []
    page.on("response", lambda r: cal.append(r) if "Calendar/prices" in r.url else None)
    time.sleep(4); accept(page); time.sleep(1)
    page.get_by_text("Gare, ville").first.click(force=True); page.keyboard.type("Lyon", delay=120); time.sleep(3)
    page.get_by_text("Lyon Part Dieu", exact=True).first.click(force=True); time.sleep(2)
    page.keyboard.type("Paris", delay=120); time.sleep(3)
    page.get_by_text("Paris Gare de Lyon", exact=True).first.click(force=True); time.sleep(10)
    days = []
    for r in cal:
        try: days += [(x["date"], x["price"]) for x in r.json() if x.get("price") is not None]
        except Exception: pass
    OUT["ouigo_calendar_priced_days"] = days[:8]
    OUT["ouigo_calendar_calls"] = len(cal)


def trainline(page):
    got = []
    page.on("response", lambda r: got.append((r.status, r.url.split("?")[0][-40:], len(r.body()) if r.status == 200 else 0)) if "journey-search" in r.url or "captcha-delivery" in r.url or "datadome" in r.url.lower() else None)
    time.sleep(45)
    OUT["trainline_net"] = got[:8]
    OUT["trainline_text"] = page.inner_text("body")[:160].replace("\n", " ")


TL = ("https://www.thetrainline.com/book/results?journeySearchType=single&origin=urn%3Atrainline%3Ageneric%3Aloc%3A4676&destination=urn%3Atrainline%3Ageneric%3Aloc%3A6625"
      f"&outwardDate={D}T08%3A00%3A00&outwardDateType=departAfter&selectedTab=train&lang=fr")
BAHN = ("https://www.bahn.de/buchung/fahrplan/suche#sts=true&so=Lyon%20Part%20Dieu&zo=Paris%20Gare%20de%20Lyon&kl=2&r=13:16:KLASSENLOS:1"
        "&soid=A%3D1%40O%3DLyon%20Part%20Dieu%40L%3D8772319%40&zoid=A%3D1%40O%3DParis%20Gare%20de%20Lyon%40L%3D8768600%40"
        f"&hd={D}T08:00:00&hza=D&ar=false&s=true&d=false&vm=00,01,02,03,04,05,06,07,08,09&fm=false&bp=false")
ALL = {"omio": ("https://www.omio.fr/", omio), "sncf": ("https://www.sncf-connect.com/", sncf),
       "bahn": (BAHN, lambda p: time.sleep(25)), "ouigo": ("https://www.ouigo.com/", ouigo), "trainline": (TL, trainline)}
JOBS = [(n, ALL[n][0], guard(n, ALL[n][1])) for n in (sys.argv[1:] or ALL)]
for name, url, fn in JOBS:
    try:
        p = StealthyFetcher.fetch(url, headless=False, solve_cloudflare=True, network_idle=False, timeout=180000, page_action=fn)
        text = p.get_all_text()
        e = EUR.findall(text)
        print(f"{name:6} status={p.status} title={(p.css('title::text').get() or '')[:50]!r} euros={len(e)} {e[:6]} extra={ {k: v for k, v in OUT.items() if k.startswith(name)} }", flush=True)
        open(f"res_{name}.txt", "w", encoding="utf-8").write(text[:5000])
    except Exception as ex:
        print(f"{name:6} ERR {str(ex)[:200]} extra={ {k: v for k, v in OUT.items() if k.startswith(name)} }", flush=True)
