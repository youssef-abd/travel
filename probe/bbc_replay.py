"""BlaBlaCar: capture edge.blablacar.fr/trip/search once in real Chrome, replay over plain HTTP with its cookies for another date."""
import json, re, time, datetime, urllib.parse as U
from curl_cffi import requests as C
from chrome import *
pw,b,ctx=session()
for p in ctx.pages[1:]:
    try: p.close()
    except Exception: pass
cap=[]; allr=[]
ctx.on("request",lambda r: allr.append(r.url) if "blablacar" in r.url and ("edge.blablacar" in r.url) else None)
ctx.on("request",lambda r: cap.append(r) if "edge.blablacar.fr/trip/search" in r.url else None)
pg=ctx.new_page(); pg.goto("https://www.blablacar.fr/bus",wait_until="domcontentloaded"); time.sleep(5)
for t in ("Tout accepter","Accepter"):
    try: pg.get_by_role("button",name=t,exact=True).first.click(timeout=2000); break
    except Exception: pass
time.sleep(1); pg.keyboard.press("Escape")
O='[role=option], [role=listbox] li'
for sel,txt in (('input[name=fromInputValue]',"Lyon"),('input[name=toInputValue]',"Barcelone")):
    e=pg.locator(sel).first; e.click(force=True); e.press_sequentially(txt,delay=100); time.sleep(3)
    o=pg.locator(O)
    for i in range(o.count()):
        x=o.nth(i)
        if x.is_visible() and x.inner_text().strip().lower().startswith(txt.lower()): x.click(force=True); break
    time.sleep(1.5)
try: pg.locator('input[name=accomodation]').first.uncheck(force=True,timeout=2000)
except Exception: pass
pg.locator('button[type=submit]:visible:has-text("Rechercher")').first.click(force=True,timeout=8000); time.sleep(15)
if not cap:
    su=[u for u in allr if u.startswith("https://www.blablacar.fr/search?")]
    if su:
        p2=ctx.new_page(); p2.goto(su[-1],wait_until="domcontentloaded"); time.sleep(15)
print("captured",len(cap),"| pages",[p.url[:90] for p in ctx.pages]); print(sorted({u.split("?")[0] for u in allr})); lp=ctx.pages[-1]; print("TEXT",lp.title(),"|",lp.inner_text("body")[:300].replace("\n"," "))
if cap:
    r=cap[-1]; q=U.parse_qs(U.urlparse(r.url).query)
    print("URL",r.url.split("?")[0]); print("params",{k:(v[0][:40]) for k,v in q.items()})
    hdr={k:v for k,v in r.headers.items() if k.lower() not in("cookie","host","content-length")}
    print("hdr names",sorted(hdr))
    ck={c["name"]:c["value"] for c in ctx.cookies() if "blablacar" in c["domain"]}
    print("cookies",len(ck),[k for k in ck if "datadome" in k.lower() or "cf" in k.lower()][:4])
    json.dump({"method":"GET","url":r.url,"headers":hdr,"cookies":ck,"body":""},open("cap_bbc.json","w",encoding="utf-8"))
    def rep(url,label):
        x=C.get(url,headers=hdr,cookies=ck,impersonate="chrome",timeout=30)
        pr=re.findall(r'"(?:amount|price|price_amount)"\s*:\s*"?([0-9.]+)',x.text)[:6]
        print(label,x.status_code,len(x.text),pr,x.text[:100].replace("\n"," ")); return x
    x=rep(r.url,"replay same"); open("bbc_resp.json","w",encoding="utf-8").write(x.text)
    dkey=[k for k in q if "date" in k.lower() or k in("db","departure")]
    print("date keys",dkey,[q[k][0] for k in dkey])
    if dkey:
        d2=(datetime.date.today()+datetime.timedelta(days=30)).isoformat()
        u2=re.sub(r"(%s=)[^&]*"%re.escape(dkey[0]),r"\g<1>"+U.quote(d2+("T08:00:00" if "T" in q[dkey[0]][0] else "")),r.url)
        rep(u2,"replay other date")
b.close(); pw.stop()
