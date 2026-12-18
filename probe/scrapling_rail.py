"""Rail Europe real search from the cloud: log form fields, XHRs, screenshots at each step."""
import re, time, json
from scrapling.fetchers import StealthyFetcher

net = []
def act(page):
    page.on("response", lambda r: net.append((r.request.method, r.status, r.url[:160])) if r.request.resource_type in ("xhr", "fetch") and "raileurope" in r.url else None)
    time.sleep(8)
    for t in ("Tout accepter", "Accepter", "Accept all", "Agree", "OK"):
        try:
            page.get_by_role("button", name=t).first.click(timeout=1500); break
        except Exception:
            pass
    time.sleep(2)
    print("inputs:", page.evaluate("[...document.querySelectorAll('input,button[role=combobox],[role=combobox]')].map(i=>[i.tagName,i.name,i.id,i.placeholder,i.type,!!i.offsetParent]).slice(0,25)"), flush=True)
    page.screenshot(path="res_rail0.png")
    def pick(sel_hint, txt, shot, pickname):
        try:
            e = page.locator(sel_hint).first
            e.click(timeout=6000, force=True)
            e.press_sequentially(txt, delay=150)
            time.sleep(4)
            page.screenshot(path=shot)
            page.get_by_text(re.compile(r"^\s*"+pickname+r"\s*$")).first.click(timeout=5000)
            time.sleep(1)
        except Exception as ex:
            print(shot, "pick ERR", str(ex)[:200], flush=True)
    pick("input[placeholder='De'], [placeholder='De'], input[aria-label*='De' i]", "Lyon", "res_rail1.png", "Lyon, France")
    pick("input[placeholder='À'], [placeholder='À'], input[aria-label*='À']", "Barcelone", "res_rail2.png", "Barcelone, Espagne")
    page.screenshot(path="res_rail3.png")
    print("body text 600:", page.inner_text("body")[:600].replace("\n", " | "), flush=True)
    try:
        page.get_by_text("Partir").first.click(timeout=3000); time.sleep(2); page.screenshot(path="res_rail_cal.png")
    except Exception as ex: print("cal ERR", str(ex)[:120], flush=True)
    for t in ("Rechercher", "Search", "Trouver", "Find"):
        try:
            page.get_by_role("button", name=re.compile(t, re.I)).first.click(timeout=3000); print("clicked", t, flush=True); break
        except Exception:
            pass
    time.sleep(25)
    page.screenshot(path="res_rail4.png")
    print('ph:', page.evaluate("[...document.querySelectorAll('input')].filter(i=>i.offsetParent).map(i=>[i.name,i.id,i.placeholder,i.type,i.getAttribute('aria-label')])"), flush=True)
    print("url after:", page.url, flush=True)
    print("results text 800:", page.inner_text("body")[:800].replace("\n", " | "), flush=True)

try:
    p = StealthyFetcher.fetch("https://www.raileurope.com/fr", headless=False, solve_cloudflare=True, network_idle=False, timeout=180000, page_action=act)
    print("status", p.status)
except Exception as e:
    print("ERR", str(e)[:300])
print("XHR:"); [print(" ", n) for n in net[:60]]
