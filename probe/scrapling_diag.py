"""Diagnostics for DB (click a ticket), SNCF Connect (dropdown/date), Ouigo (form), Omio (show more). Screenshots + element dumps."""
import re, sys, time, traceback
from scrapling.fetchers import StealthyFetcher
sys.path.insert(0, "cloud")
from base import consent, norm
DATE = "2027-01-13"

def run(name, url, fn):
    def safe(page):
        try: fn(page)
        except Exception: print(name, "ERR", traceback.format_exc()[-500:], flush=True)
        try: page.screenshot(path=f"res_{name}_end.png", timeout=8000)
        except Exception: pass
    try: StealthyFetcher.fetch(url, headless=False, solve_cloudflare=True, network_idle=False, timeout=230000, page_action=safe)
    except Exception as e: print(name, "FETCH ERR", str(e)[:200], flush=True)

def euros(page): return re.findall(r"\d+,\d\d ?€|\d+ ?€", norm(page.inner_text("body")))[:8]

def db(page):
    time.sleep(6); consent(page, ("Alle Cookies erlauben", "Allow all cookies")); time.sleep(1)
    link = "https://www.bahn.de/buchung/fahrplan/suche#sts=true&so=LYON&zo=PARIS&kl=2&r=13:16:KLASSENLOS:1&soid=A%3D1%40O%3DLYON%40X%3D4863811%40Y%3D45702255%40U%3D80%40L%3D8796002%40&zoid=A%3D1%40O%3DPARIS%40X%3D2333681%40Y%3D48861496%40U%3D80%40L%3D8796001%40&hd=" + DATE + "T06:00:00&hza=D&ar=false&s=true&d=false&vm=00,01,02,03,04,05,06,07,08,09&fm=false&bp=false"
    page.goto(link, wait_until="domcontentloaded"); time.sleep(20); consent(page, ("Alle Cookies erlauben", "Allow all cookies")); time.sleep(10)
    print("DB before", euros(page), flush=True)
    page.get_by_text("Preis ermitteln").first.click(timeout=5000); time.sleep(8)
    print("DB after Preis ermitteln click", euros(page), page.url[-80:], flush=True); page.screenshot(path="res_db_a.png")
    n = norm(page.inner_text("body")); i = n.find("Preis"); print("DB text near", n[max(0, i-200):i+500], flush=True)
    try:
        page.get_by_text("Details").first.click(timeout=4000); time.sleep(4); print("DB after Details", euros(page), flush=True); page.screenshot(path="res_db_b.png")
    except Exception as ex: print("DB details ERR", str(ex)[:100], flush=True)
    try:
        page.get_by_role("button", name=re.compile(r"^Weiter$")).first.click(timeout=5000); time.sleep(12)
        print("DB after Weiter", euros(page), page.url[:100], flush=True); page.screenshot(path="res_db_c.png")
        print("DB offers text", norm(page.inner_text("body"))[:900], flush=True)
    except Exception as ex: print("DB weiter ERR", str(ex)[:100], flush=True)

def sncf(page):
    time.sleep(5); consent(page); time.sleep(1)
    page.locator('[role=tab]:has-text("Trains")').first.click(force=True); time.sleep(2)
    inp = page.locator("input:visible"); print("SNCF inputs", inp.count(), flush=True)
    inp.nth(0).click(force=True); page.keyboard.type("Lyon", delay=130); time.sleep(4)
    page.screenshot(path="res_sncf_a.png")
    print("SNCF dropdown dump", page.evaluate("""() => [...document.querySelectorAll('body *')].filter(e => e.offsetParent && e.children.length === 0 && /^Lyon/i.test((e.innerText||'').trim()) ).slice(0,10).map(e => [e.tagName, e.className.toString().slice(0,60), e.getAttribute('role'), e.parentElement.tagName, e.parentElement.getAttribute('role'), e.innerText.slice(0,40)])"""), flush=True)

def ouigo(page):
    time.sleep(6); consent(page); time.sleep(2); page.screenshot(path="res_ouigo_a.png")
    print("OUIGO inputs", page.evaluate("[...document.querySelectorAll('input,button,[role=combobox]')].filter(e=>e.offsetParent).map(e=>[e.tagName,e.type,e.placeholder,e.getAttribute('aria-label'),(e.innerText||'').slice(0,25),e.id]).slice(0,30)"), flush=True)
    try:
        page.get_by_text("Gare, ville").first.click(force=True, timeout=4000); time.sleep(2); page.keyboard.type("Lyon", delay=130); time.sleep(4); page.screenshot(path="res_ouigo_b.png")
        print("OUIGO after typing", norm(page.inner_text("body"))[:600], flush=True)
    except Exception as ex: print("OUIGO click ERR", str(ex)[:100], flush=True)

def omio(page):
    time.sleep(5); consent(page); time.sleep(1)
    page.evaluate("""([o, d, date]) => { const f = document.querySelector('input[name=departure_fk]').form;
      f.querySelector('input[name=departure_fk]').value = o; f.querySelector('input[name=arrival_fk]').value = d;
      f.querySelector('input[name=departure_date]').value = date; const t = f.querySelector('input[name=travel_mode]'); if (t) t.value = 'train';
      HTMLFormElement.prototype.submit.call(f) }""", ["363788", "320756", "13/01/2027"])
    time.sleep(40); pg = page.context.pages[-1]
    n0 = len(re.findall(r"\d\d:\d\d \| \d+ \| h", norm(pg.inner_text("body"))))
    for i in range(4):
        try: pg.get_by_text(re.compile(r"Afficher les trains")).first.click(timeout=3000); time.sleep(5)
        except Exception as ex: print("OMIO more ERR", str(ex)[:80], flush=True); break
    n1 = len(re.findall(r"\d\d:\d\d \| \d+ \| h", norm(pg.inner_text("body"))))
    print("OMIO cards before/after", n0, n1, flush=True)
    print("OMIO tail", norm(pg.inner_text("body"))[-600:], flush=True)

run("db", "https://www.bahn.de/", db)
run("sncf", "https://www.sncf-connect.com/", sncf)
run("ouigo", "https://www.ouigo.com/", ouigo)
run("omio", "https://www.omio.fr/", omio)
