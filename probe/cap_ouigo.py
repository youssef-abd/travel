import time,json
from chrome import *
pw,b,ctx=session()
for p in ctx.pages[1:]:
    try: p.close()
    except Exception: pass
pg=ctx.new_page(); reqs=[]
pg.on("request",lambda r: reqs.append(r) if "api-fr.ouigo.com" in r.url else None)
pg.goto("https://www.ouigo.com/",wait_until="domcontentloaded"); time.sleep(5); cookies(pg); time.sleep(1)
for q in ("Lyon","Paris"):
    pg.get_by_text("Gare, ville").first.click(force=True); pg.keyboard.type(q,delay=90); time.sleep(2.5)
    pg.keyboard.press("ArrowDown"); pg.keyboard.press("Enter"); time.sleep(1.5)
time.sleep(8)
seen=set()
for r in reqs:
    k=(r.method,r.url.split("?")[0])
    if k in seen: continue
    seen.add(k); print(r.method,r.url[:300]); print(" BODY",(r.post_data or "")[:400])
    h={k2:v for k2,v in r.headers.items() if k2.lower() in("authorization","x-api-key","content-type","accept","origin","referer","x-client","ocp-apim-subscription-key") or k2.lower().startswith("x-")}
    print(" HDR",json.dumps(h)[:500])
    try: print(" RESP",r.response().text()[:500])
    except Exception as e: print(" resp err",e)
print("all api urls:",sorted({r.url.split('?')[0] for r in reqs})[:20])
b.close(); pw.stop()
