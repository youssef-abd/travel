import json,re,time
from chrome import *
pw,b,ctx=session()
for p in ctx.pages[1:]:
    try: p.close()
    except Exception: pass
pg=ctx.new_page(); net=[]
def on(r):
    try:
        u=r.url
        if "checkmybus" in u and r.request.resource_type in("xhr","fetch","document"):
            t=r.text() if r.status==200 else ""
            net.append((r.request.method,r.status,u[:170],len(t),r.request.post_data[:200] if r.request.post_data else ""))
    except Exception: pass
pg.on("response",on)
pg.goto("https://www.checkmybus.fr/",wait_until="domcontentloaded"); time.sleep(5); cookies(pg); time.sleep(1)
print(pg.evaluate("()=>[...document.querySelectorAll('input')].filter(i=>i.offsetParent).map(i=>[i.name,i.id,i.placeholder,i.type])"))
b.close(); pw.stop()
for n in net: print(n)
