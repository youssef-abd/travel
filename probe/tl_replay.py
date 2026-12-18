"""Trainline: capture the journey-search request once in real Chrome, then replay it over plain HTTP with the session cookies and a new date."""
import json, re, time, datetime
from curl_cffi import requests as C
from chrome import *
pw,b,ctx=session()
for p in ctx.pages[1:]:
    try: p.close()
    except Exception: pass
pg=ctx.new_page(); cap=[]
pg.on("request",lambda r: cap.append(r) if "api/journey-search" in r.url and r.method=="POST" else None)
d=datetime.date.today()+datetime.timedelta(days=14)
u=f"https://www.thetrainline.com/book/results?journeySearchType=single&origin=urn%3Atrainline%3Ageneric%3Aloc%3A4676&destination=urn%3Atrainline%3Ageneric%3Aloc%3A6625&outwardDate={d}T08%3A00%3A00&outwardDateType=departAfter&selectedTab=train&lang=fr"
pg.goto(u,wait_until="domcontentloaded"); time.sleep(6); cookies(pg); time.sleep(12)
print("captured",len(cap))
if cap:
    r=cap[0]; body=r.post_data or ""; hdr={k:v for k,v in r.headers.items() if k.lower() not in ("cookie","content-length","host")}
    ck={c["name"]:c["value"] for c in ctx.cookies() if "thetrainline" in c["domain"]}
    print("body keys",list(json.loads(body).keys())[:10] if body.startswith("{") else body[:100]); print("hdr names",sorted(hdr)[:20]); print("cookies",len(ck),"datadome" in ck)
    # replay, same date then a different date
    def rep(bd,label):
        x=C.post(r.url,data=bd,headers=hdr,cookies=ck,impersonate="chrome",timeout=30)
        t=x.text; prices=re.findall(r'"(?:amount|price)"\s*:\s*([0-9.]+)',t)[:6]
        print(label,x.status_code,len(t),prices,t[:120].replace("\n"," ")); return x
    json.dump({"method":"POST","url":r.url,"headers":hdr,"cookies":ck,"body":body},open("cap_tl.json","w",encoding="utf-8"))
    dd=[c for c in ctx.cookies() if c["name"]=="datadome"]
    print("datadome cookie expires in days:",[round((c["expires"]-time.time())/86400,1) for c in dd])
    x0=rep(body,"replay same body"); open("tl_resp.json","w",encoding="utf-8").write(x0.text)
    try:
        j=x0.json(); loc=j["data"]["journeySearch"].get("locations") or {}
        print("locations:",[(k[:12],(v.get("name") if isinstance(v,dict) else v)) for k,v in list(loc.items())[:6]])
        js=j["data"]["journeySearch"]; print("keys",list(js.keys())[:12]); print("transit",json.dumps(json.loads(body).get("transitDefinitions"))[:300])
    except Exception as e: print("parse",e)
    d2=(d+datetime.timedelta(days=7)).isoformat()
    b2=re.sub(r"\d{4}-\d{2}-\d{2}",d2,body,count=1)
    rep(b2,"replay +7 days")
b.close(); pw.stop()
