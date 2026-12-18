import sys,time,re
from chrome import *
which=sys.argv[1]
pw,b,ctx=session(); 
for p in ctx.pages[1:]:
    try: p.close()
    except Exception: pass
pg=ctx.new_page(); net=[]
def on(r):
    try:
        if "json" in r.headers.get("content-type","") and r.status==200:
            t=r.text()
            if len(t)>1500 and re.search(r"pric|prix|fare|amount|cents",t,re.I): net.append((r.url[:130],len(t)))
    except Exception: pass
pg.on("response",on)
def pick(txt):
    time.sleep(2.5)
    opts=pg.locator('[role=option], [role=listbox] li, li[class*=uggest], li[class*=tem], [class*=autocomplete] li, [class*=uggestion]')
    n=opts.count(); print(" options",n,[opts.nth(i).inner_text()[:22].replace("\n"," ") for i in range(min(n,5))])
    for i in range(n):
        o=opts.nth(i)
        try:
            if o.is_visible() and txt.lower() in o.inner_text().lower(): o.click(force=True); return True
        except Exception: pass
    pg.keyboard.press("ArrowDown"); pg.keyboard.press("Enter"); return False
if which=="ouigo":
    pg.goto("https://www.ouigo.com/",wait_until="domcontentloaded"); time.sleep(5); cookies(pg); time.sleep(1)
    pg.get_by_text("Gare, ville").first.click(force=True); pg.keyboard.type("Lyon",delay=90); pick("Lyon")
    time.sleep(1); pg.get_by_text("Gare, ville").first.click(force=True); pg.keyboard.type("Paris",delay=90); pick("Paris")
    time.sleep(1); pg.locator("button:has(svg)").last.click(force=True,timeout=5000)
else:
    pg.goto("https://www.sncf-connect.com/",wait_until="domcontentloaded"); time.sleep(5); cookies(pg); time.sleep(1)
    pg.get_by_text("Trains",exact=True).first.click(force=True); time.sleep(2)
    print(pg.evaluate("()=>[...document.querySelectorAll('input')].filter(e=>e.offsetParent).map(e=>[e.name,e.id,e.placeholder,e.getAttribute('aria-label')])"))
    inp=pg.locator("input:visible")
    inp.nth(0).click(force=True); pg.keyboard.type("Lyon",delay=90); pick("Lyon")
    time.sleep(1); inp=pg.locator("input:visible"); inp.nth(1).click(force=True); pg.keyboard.type("Paris",delay=90); pick("Paris")
    time.sleep(1); pg.get_by_role("button",name=re.compile("Rechercher",re.I)).last.click(force=True,timeout=5000)
time.sleep(15)
print("pages",[p.url[:140] for p in ctx.pages]); pg=ctx.pages[-1]
body=pg.inner_text("body"); e=re.findall(r"\d+[,.]?\d*\s?€|€\s?\d+",body)
print("title",pg.title(),"| euros",len(e),e[:8],"| challenge",re.findall(r"captcha|robot|verify|Access Denied",body[:1500],re.I)[:3])
for n in net[:6]: print("JSON",n)
open(f"res_{which}.txt","w",encoding="utf-8").write(body[:5000])
b.close(); pw.stop()
