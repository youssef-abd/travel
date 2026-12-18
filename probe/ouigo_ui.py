import time,json
from chrome import *
pw,b,ctx=session()
for p in ctx.pages[1:]:
    try: p.close()
    except Exception: pass
pg=ctx.new_page(); reqs=[]
pg.on("request",lambda r: reqs.append(r) if "ouigo" in r.url and ("api" in r.url) and "Token" not in r.url and "Stations" not in r.url else None)
pg.goto("https://www.ouigo.com/",wait_until="domcontentloaded"); time.sleep(5); cookies(pg); time.sleep(1)
pg.get_by_text("Gare, ville").first.click(force=True); pg.keyboard.type("Lyon",delay=90); time.sleep(2.5)
pg.get_by_text("Lyon Part Dieu",exact=True).first.click(force=True); time.sleep(2)
pg.keyboard.type("Paris",delay=90); time.sleep(2.5)
pg.get_by_text("Paris Gare de Lyon",exact=True).first.click(force=True); time.sleep(3)
pg.screenshot(path="ouigo2.png")
try: pg.locator("button:has(svg)").filter(has_text="").last.click(force=True,timeout=4000)
except Exception as e: print("submit",str(e)[:80])
time.sleep(12)
print("url",pg.url[:200], "pages",[p.url[:120] for p in ctx.pages])
seen=set()
for r in reqs:
    k=(r.method,r.url.split("?")[0])
    if k in seen: continue
    seen.add(k); print(r.method,r.url[:260]); print("  BODY",(r.post_data or "")[:500])
    try: print("  RESP",r.response().text()[:400])
    except Exception as e: print("  resp err")
b.close(); pw.stop()
