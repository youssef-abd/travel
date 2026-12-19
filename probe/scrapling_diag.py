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
    print("DB switches", page.evaluate("[...document.querySelectorAll('[role=switch],input[type=checkbox]')].map(e=>[e.tagName,e.getAttribute('role'),e.getAttribute('aria-label'),e.checked,(e.closest('label')||e.parentElement).innerText.slice(0,30)])"), flush=True)
    try:
        page.get_by_role("switch").last.click(timeout=4000); time.sleep(12); print("DB after switch", euros(page), flush=True); page.screenshot(path="res_db_d.png")
    except Exception as ex: print("DB switch ERR", str(ex)[:120], flush=True)
    try:
        page.locator("button:has-text('Weiter')").first.click(timeout=5000); time.sleep(12)
        print("DB after Weiter", euros(page), page.url[:90], flush=True); page.screenshot(path="res_db_c.png")
        print("DB offers text", norm(page.inner_text("body"))[:1200], flush=True)
    except Exception as ex: print("DB weiter ERR", str(ex)[:120], flush=True)

def sncf(page):
    time.sleep(5); consent(page); time.sleep(1)
    page.locator('[role=tab]:has-text("Trains")').first.click(force=True); time.sleep(2)
    inp = page.locator("input:visible")
    inp.nth(0).click(force=True); page.keyboard.type("Lyon", delay=130); time.sleep(3); page.keyboard.press("ArrowDown"); page.keyboard.press("Enter"); time.sleep(1.5)
    inp = page.locator("input:visible"); inp.nth(1).click(force=True); page.keyboard.type("Paris", delay=130); time.sleep(3); page.keyboard.press("ArrowDown"); page.keyboard.press("Enter"); time.sleep(1.5)
    page.screenshot(path="res_sncf_b.png")
    try:
        page.get_by_text(re.compile(r"Aller.*\d+h")).first.click(timeout=4000); time.sleep(2)
    except Exception as ex: print("SNCF date open ERR", str(ex)[:100], flush=True)
    page.screenshot(path="res_sncf_c.png")
    print("SNCF dialog els", page.evaluate("[...document.querySelectorAll('input,select,button,[role=combobox],[role=gridcell]')].filter(e=>e.offsetParent).map(e=>[e.tagName,e.type,e.placeholder,(e.innerText||'').slice(0,18),e.getAttribute('aria-label'),e.value]).slice(0,70)"), flush=True)

def ouigo(page):
    time.sleep(6); consent(page); time.sleep(2)
    page.get_by_text("Gare, ville").first.click(force=True, timeout=4000); time.sleep(1.5); page.keyboard.type("Lyon", delay=130); time.sleep(3)
    page.get_by_text("Lyon toutes gares").first.click(timeout=4000); time.sleep(2)
    page.keyboard.type("Paris", delay=130); time.sleep(3)
    page.get_by_text("Paris toutes gares").first.click(timeout=4000); time.sleep(2)
    page.screenshot(path="res_ouigo_c.png")
    print("OUIGO after stations", norm(page.inner_text("body"))[:500], flush=True)
    try:
        page.get_by_text(re.compile(r"\d\d/\d\d/\d{4}")).first.click(timeout=4000); time.sleep(3); page.screenshot(path="res_ouigo_d.png")
        print("OUIGO cal els", page.evaluate("[...document.querySelectorAll('button,[role=gridcell],td')].filter(e=>e.offsetParent&&/^\\d+/.test((e.innerText||'').trim())).map(e=>[e.tagName,(e.innerText||'').replace(/\\n/g,' ').slice(0,20),e.getAttribute('aria-label')]).slice(0,40)"), flush=True)
    except Exception as ex: print("OUIGO date ERR", str(ex)[:120], flush=True)

def omio(page):
    time.sleep(5); consent(page); time.sleep(1)
    page.evaluate("""([o, d, date]) => { const f = document.querySelector('input[name=departure_fk]').form;
      f.querySelector('input[name=departure_fk]').value = o; f.querySelector('input[name=arrival_fk]').value = d;
      f.querySelector('input[name=departure_date]').value = date; const t = f.querySelector('input[name=travel_mode]'); if (t) t.value = 'train';
      HTMLFormElement.prototype.submit.call(f) }""", ["363788", "320756", "13/01/2027"])
    time.sleep(40); pg = page.context.pages[-1]
    cnt = lambda: len(re.findall(r"\d\d:\d\d \| \d+ \| h", norm(pg.inner_text("body"))))
    print("OMIO cards start", cnt(), flush=True)
    for i in range(6):
        try: pg.get_by_text(re.compile(r"Afficher les trains")).last.click(timeout=3000); time.sleep(5); print("OMIO cards", cnt(), flush=True)
        except Exception as ex: print("OMIO more ERR", str(ex)[:80], flush=True); break
    n = norm(pg.inner_text("body")); i = n.rfind("Afficher les trains"); print("OMIO around button", n[max(0, i-200):i+150], flush=True)

run("db", "https://www.bahn.de/", db)
run("sncf", "https://www.sncf-connect.com/", sncf)
run("ouigo", "https://www.ouigo.com/", ouigo)
run("omio", "https://www.omio.fr/", omio)
