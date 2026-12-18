import re, time, json
from scrapling.fetchers import StealthyFetcher
HASH = "#results/type=O;from=10154;to=1064945;dep=2027-01-12;adults=1;adultAges=30;buyPath=HOME_RAIL_TAB;internalSearch=true;trainSearch=true"
def deep(name, base):
    def act(page):
        time.sleep(6)
        for t in ("Accepter et fermer", "Tout accepter", "Accept all"):
            try: page.get_by_text(t).first.click(timeout=2500); break
            except Exception: pass
        time.sleep(30)
        txt = page.inner_text("body"); open(f"res_{name}_deep.txt", "w", encoding="utf-8").write(txt)
        print(name, "URL", page.url[:120], flush=True)
        print(name, "TEXT", txt[:700].replace("\n", " | "), flush=True)
        print(name, "PRICES", re.findall(r"\d+[,.]?\d*\s?€", txt)[:10], flush=True)
        page.screenshot(path=f"res_{name}_deep.png")
    try: StealthyFetcher.fetch(base + HASH, headless=False, solve_cloudflare=True, network_idle=False, timeout=200000, page_action=act)
    except Exception as e: print(name, "ERR", str(e)[:200], flush=True)
deep("opodo", "https://www.opodo.fr/travel/trains/?step=departure")
deep("govoyages", "https://www.govoyages.com/travel/trains/?step=departure")
def sleeper():
    def act(page):
        time.sleep(8)
        for t in ("Accept all", "Accept", "Allow all"):
            try: page.get_by_role("button", name=t).first.click(timeout=1500); break
            except Exception: pass
        try:
            page.get_by_text("Choose a station").first.click(timeout=4000); time.sleep(1.5)
            page.get_by_text("Paris-Nord", exact=True).first.click(timeout=4000); time.sleep(1.5)
            page.get_by_text("Choose a station").first.click(timeout=4000); time.sleep(1.5)
            page.get_by_text("Berlin Hbf", exact=True).last.click(timeout=4000); time.sleep(1.5)
            page.locator("#departureDate").click(force=True, timeout=4000); time.sleep(1.5)
            for _ in range(2):
                page.locator("[class*=next], [aria-label*=ext]").first.click(timeout=2000); time.sleep(0.6)
            page.screenshot(path="res_sleeper3.png")
            print("sleeper CAL", page.inner_text("body")[:500].replace("\n", " | "), flush=True)
            page.get_by_text("14", exact=True).last.click(timeout=3000); time.sleep(1)
            page.get_by_text("Search tickets").first.click(timeout=4000)
        except Exception as ex: print("sleeper flow ERR", str(ex)[:250], flush=True)
        time.sleep(25)
        page.screenshot(path="res_sleeper4.png")
        print("sleeper URL", page.url[:140], flush=True)
        t = page.inner_text("body"); print("sleeper TEXT", t[:1200].replace("\n", " | "), flush=True)
        print("sleeper PRICES", re.findall(r"€\s?\d+[,.]?\d*|\d+[,.]?\d*\s?€", t)[:10], flush=True)
    try: StealthyFetcher.fetch("https://booking.europeansleeper.eu/en", headless=False, solve_cloudflare=True, network_idle=False, timeout=200000, page_action=act)
    except Exception as e: print("sleeper ERR", str(e)[:200], flush=True)
sleeper()
