"""SNCF Connect: drives the home search form with the station names (first look: save the results page text and URL)."""
import re, time
from base import consent, fetch, norm


def _pick(page, text):
    time.sleep(4)
    opts = page.locator("[role=option], [role=listbox] li, li[class*=uggest]")
    print("SNCF options:", [opts.nth(i).inner_text()[:40].replace("\n", " ") for i in range(min(opts.count(), 8))], flush=True)
    for i in range(opts.count()):
        try:
            o = opts.nth(i)
            if o.is_visible() and o.inner_text().strip().lower().startswith(text.lower()):
                o.click(force=True); return True
        except Exception:
            pass
    page.keyboard.press("ArrowDown"); page.keyboard.press("Enter"); return False


def search(origin, dest, date):
    box = {}

    def act(page):
        time.sleep(5); consent(page); time.sleep(1)
        page.locator('[role=tab]:has-text("Trains")').first.click(force=True); time.sleep(2)
        inp = page.locator("input:visible")
        inp.nth(0).click(force=True); page.keyboard.type(origin, delay=120); _pick(page, origin); time.sleep(1.5)
        inp = page.locator("input:visible")
        inp.nth(1).click(force=True); page.keyboard.type(dest, delay=120); _pick(page, dest); time.sleep(1.5)
        try:
            page.get_by_text(re.compile(r"Aller\s+\d+ \w+\.?,? \d+h")).first.click(force=True, timeout=4000); time.sleep(2)
        except Exception as ex: print("SNCF date open ERR", str(ex)[:100], flush=True)
        print("SNCF date fields:", page.evaluate("[...document.querySelectorAll('input,select,[role=combobox],button')].filter(i=>i.offsetParent&&/JJ|20h|heure|Aller|Confirmer|^\\d+$/i.test((i.placeholder||'')+(i.innerText||'')+(i.getAttribute('aria-label')||'')+(i.value||''))).map(i=>[i.tagName,i.type,i.placeholder,(i.innerText||'').slice(0,20),i.getAttribute('aria-label'),i.value]).slice(0,40)"), flush=True)
        box["form"] = page.inner_text("body")[:1500]
        page.screenshot(path="res_sncf_form.png")
        page.get_by_role("button", name=re.compile("Rechercher", re.I)).last.click(force=True, timeout=8000)
        time.sleep(35)
        box["link"] = page.url; box["text"] = page.inner_text("body"); page.screenshot(path="res_sncf_results.png")

    fetch("https://www.sncf-connect.com/", act)
    return parse(box.get("text", ""), date, box.get("link", "")), "URL " + box.get("link", "") + "\nFORM " + box.get("form", "") + "\n" + box.get("text", "")


def parse(text, date, link):
    return []
