import time,json
from chrome import *
pw,b,ctx=session()
for p in ctx.pages[1:]:
    try: p.close()
    except Exception: pass
pg=ctx.new_page(); pg.goto("https://www.omio.fr/",wait_until="domcontentloaded"); time.sleep(5); cookies(pg); time.sleep(1)
O='[role=option], [role=listbox] li, ul[class*=uggest] li, li[data-test*=uggest], [data-e2e*=uggest]'
for sel,txt in (('input[placeholder^="De"]',"Lyon"),('input[placeholder^="Vers"]',"Barcelona"),('input[placeholder^="Vers"]',"Paris"),('input[placeholder^="Vers"]',"Milan")):
    e=pg.locator(sel).first; e.click(force=True); e.fill(""); time.sleep(.5); e.press_sequentially(txt,delay=120); time.sleep(4)
    o=pg.locator(O)
    for i in range(o.count()):
        x=o.nth(i)
        if x.is_visible() and x.inner_text().strip().lower().startswith(txt.lower()): x.click(force=True); break
    time.sleep(1.5)
    print(txt, pg.evaluate("()=>Object.fromEntries([...document.querySelectorAll('input[type=hidden]')].filter(i=>/fk|date|travel_mode|spa/.test(i.name)).map(i=>[i.name,i.value]))"))
b.close(); pw.stop()
