import json,time
from chrome import *
pw,b,ctx=session()
for p in ctx.pages[1:]:
    try: p.close()
    except Exception: pass
cap=[]
ctx.on("request",lambda r: cap.append(r) if "edge.blablacar.fr" in r.url else None)
pg=ctx.new_page(); pg.goto("https://www.blablacar.fr/bus",wait_until="domcontentloaded"); time.sleep(5)
for t in ("Tout accepter","Accepter"):
    try: pg.get_by_role("button",name=t,exact=True).first.click(timeout=2000); break
    except Exception: pass
time.sleep(4); pg.keyboard.press("Escape"); e=pg.locator('input[name=fromInputValue]').first; e.click(force=True); time.sleep(1.5); e.press_sequentially("Lyon",delay=200); time.sleep(6)
print("n",len(cap)); print(sorted({(r.method,r.url[:140]) for r in cap})[:14]); cap[:]=[r for r in cap if "uggest" in r.url and "Ly" in r.url]
if cap:
    r=cap[-1]; print(r.url); print({k:v[:30] for k,v in r.headers.items() if k.lower() in("authorization","x-client","x-locale","x-visitor-id","accept")})
    print(r.response().text()[:700])
b.close(); pw.stop()
