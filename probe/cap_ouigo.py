import time,json
from chrome import *
pw,b,ctx=session(); pg=ctx.new_page(); reqs=[]
pg.on("request",lambda r: reqs.append(r) if "api-fr.ouigo.com" in r.url and "Calendar/prices" in r.url else None)
pg.goto("https://www.ouigo.com/",wait_until="domcontentloaded"); time.sleep(5); cookies(pg); time.sleep(1)
pg.get_by_text("Gare, ville").first.click(force=True); pg.keyboard.type("Lyon",delay=90); time.sleep(2.5)
pg.locator("text=/^Lyon/i").locator("visible=true").first.click(force=True)
time.sleep(1); pg.get_by_text("Gare, ville").first.click(force=True); pg.keyboard.type("Paris",delay=90); time.sleep(2.5)
pg.locator("text=/^Paris/i").locator("visible=true").first.click(force=True); time.sleep(8)
for r in reqs[:2]:
    print(r.method,r.url); print(json.dumps({k:v for k,v in r.headers.items() if k.lower() not in("cookie",)},indent=0)[:900]); print("BODY",(r.post_data or "")[:500])
    print("RESP",r.response().text()[:600])
b.close(); pw.stop()
