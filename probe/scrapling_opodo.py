import re, time, json, sys
from scrapling.fetchers import StealthyFetcher
SITE = sys.argv[1] if len(sys.argv) > 1 else "opodo"
URL = {"opodo": "https://www.opodo.fr/trains/", "govoyages": "https://www.govoyages.com/trains/"}[SITE]
net = []
def act(page):
    page.on("response", lambda r: net.append((r.request.method, r.status, r.url[:200])) if r.request.resource_type in ("xhr", "fetch", "document") and re.search(r"search|train|result|itinerar|offer|fare|travel", r.url, re.I) and not re.search(r"google|doubleclick|autocomplete|trustpilot|didomi|analytics", r.url) else None)
    time.sleep(8)
    for t in ("Accepter et fermer", "Tout accepter", "Accept all"):
        try: page.get_by_text(t).first.click(timeout=2500); print("consent", t, flush=True); break
        except Exception: pass
    time.sleep(2)
    def pick(ph, txt):
        e = page.locator(f"input[placeholder^=\"{ph}\"]").first
        e.click(force=True, timeout=5000); e.press_sequentially(txt, delay=140); time.sleep(3.5)
        page.keyboard.press("ArrowDown"); page.keyboard.press("Enter"); time.sleep(1.5)
    pick("D'où", "Lyon"); pick("Où allez", "Barcelone")
    try: page.get_by_text("Aller simple").first.click(timeout=3000)
    except Exception as ex: print("oneway ERR", str(ex)[:100], flush=True)
    try:
        page.locator("input[placeholder^='Départ le']").first.click(force=True, timeout=4000); time.sleep(1.5)
        for _ in range(3):
            if page.get_by_text(re.compile(r"janvier\W*(20)?27", re.I)).count(): break
            page.locator("[class*=next], [aria-label*=uivant], [aria-label*=ext]").first.click(timeout=2000); time.sleep(0.6)
        page.screenshot(path=f"res_{SITE}4.png")
        page.get_by_text(re.compile(r"^12$")).first.click(timeout=4000); time.sleep(1.5)
    except Exception as ex: print("date ERR", str(ex)[:200], flush=True)
    page.screenshot(path=f"res_{SITE}5.png")
    for t in (r"Rechercher", r"Chercher", r"Recherche"):
        try: page.get_by_role("button", name=re.compile(t, re.I)).first.click(timeout=3000); print("clicked", t, flush=True); break
        except Exception: pass
    time.sleep(40)
    page.screenshot(path=f"res_{SITE}6.png")
    print("URL", page.url, flush=True)
    txt = page.inner_text("body"); open(f"res_{SITE}_text.txt", "w", encoding="utf-8").write(txt)
    print("TEXT", txt[:1200].replace("\n", " | "), flush=True)
    print("PRICES", re.findall(r"\d+[,.]?\d*\s?€", txt)[:15], flush=True)
try: StealthyFetcher.fetch(URL, headless=False, solve_cloudflare=True, network_idle=False, timeout=240000, page_action=act)
except Exception as e: print("ERR", str(e)[:300])
for x in net[:25]: print("NET", x)
