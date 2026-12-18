"""Rail Europe real search: fill the form's hidden fields, submit, read results + XHRs."""
import time, json, re
from scrapling.fetchers import StealthyFetcher
net = []
def act(page):
    page.on("response", lambda r: net.append((r.request.method, r.status, r.url[:170])) if r.request.resource_type in ("xhr", "fetch", "document") and "raileurope" in r.url and "collect" not in r.url else None)
    time.sleep(8)
    for t in ("Tout accepter", "Accepter", "Accept all"):
        try: page.get_by_role("button", name=t).first.click(timeout=1500); break
        except Exception: pass
    time.sleep(2)
    try:
        page.get_by_text("USD").first.click(timeout=4000); time.sleep(2); page.screenshot(path="res_rail_cur.png")
        page.get_by_text(re.compile(r"EUR|Euro", re.I)).first.click(timeout=4000); time.sleep(4)
        print("CUR now", page.inner_text("header")[:200].replace("\n"," | "), flush=True)
    except Exception as ex: print("CUR ERR", str(ex)[:150], flush=True)
    page.evaluate("""async () => {
      const get = async q => (await (await fetch('/fr/whitelabel_station_suggestions?q='+q+'&limit=3&ignore_session=1')).json())[0];
      const a = await get('lyon'), b = await get('barcelon');
      const f = document.querySelector("input[name='search[start_station]']").closest('form');
      const set = (n, v) => { const e = f.querySelector("[name='"+n+"']"); if (e) e.value = v; };
      set('search[start_station]', a.name); set('search[start_station_id]', a.id); set('search_start_station_data', JSON.stringify(a));
      set('search[finish_station]', b.name); set('search[finish_station_id]', b.id); set('search_finish_station_data', JSON.stringify(b));
      set('search[departure_date]', '2027-01-12');
      f.querySelector("[value=oneway]").checked = true;
      HTMLFormElement.prototype.submit.call(f);
    }""")
    time.sleep(35)
    page.screenshot(path="res_rail5.png")
    print("URL", page.url, flush=True)
    txt = page.inner_text("body")
    open("res_rail_text.txt", "w", encoding="utf-8").write(txt)
    print("TEXT", txt[:1500].replace("\n", " | "), flush=True)
    print("PRICES", re.findall(r"\d+[,.]?\d*\s?(?:€|EUR|\$|USD)", txt)[:15], flush=True)
try:
    StealthyFetcher.fetch("https://www.raileurope.com/fr", headless=False, solve_cloudflare=True, network_idle=False, timeout=240000, page_action=act)
except Exception as e: print("ERR", str(e)[:300])
print("NET:"); [print(" ", n) for n in net[:40]]
