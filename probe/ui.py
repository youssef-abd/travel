import sys,time,json,re
from chrome import *
def run(site,url,o_sel,d_sel,submit_sel,orig="Lyon",dest="Barcelone",wait=28):
    pw,b,ctx=session(); pg=ctx.new_page(); net=[]
    def on(r):
        try:
            ct=r.headers.get("content-type","")
            if "json" in ct and r.status==200:
                t=r.text()
                if len(t)>1500 and re.search(r"pric|prix|fare|amount|cents",t,re.I): net.append((r.url[:150],len(t)))
        except Exception: pass
    pg.on("response",on)
    pg.goto(url,wait_until="domcontentloaded",timeout=45000); time.sleep(4); cookies(pg); time.sleep(1); pg.keyboard.press('Escape'); time.sleep(1)
    if 'blablacar' in url:
        try: pg.get_by_role('button',name='Tout accepter').first.click(timeout=2000)
        except Exception: pass
    for sel,txt in ((o_sel,orig),(d_sel,dest)):
        e=pg.locator(sel).first; e.click(force=True); e.press_sequentially(txt,delay=90); time.sleep(6)
        opts=pg.locator('[role=option], [role=listbox] li, ul[class*=uggest] li, li[data-test*=uggest], [data-e2e*=uggest], [data-test*=option]')
        n=opts.count(); print("options:",n,[opts.nth(i).inner_text()[:25].replace("\n"," ") for i in range(min(n,4))])
        pick=None
        for i in range(n):
            o=opts.nth(i)
            try:
                if o.is_visible() and o.inner_text().strip().lower().startswith(txt.lower()): pick=o; break
            except Exception: pass
        if pick: pick.click(force=True)
        else: pg.keyboard.press("ArrowDown"); pg.keyboard.press("Enter")
        time.sleep(1.5)
    try: pg.locator('input[type=checkbox]').first.uncheck(force=True,timeout=2000)
    except Exception: pass
    pg.locator(submit_sel).first.click(force=True,timeout=8000); time.sleep(wait)
    print('pages:',[p.url[:120] for p in ctx.pages]); pg=ctx.pages[-1]; pg.bring_to_front()
    body=pg.inner_text("body")
    print(site,"URL:",pg.url[:300]); print("title:",pg.title())
    print("euros in page:",len(re.findall(r"\d+[,.]?\d*\s?€|€\s?\d+",body)),"|",re.findall(r"\d+[,.]?\d*\s?€|€\s?\d+",body)[:8])
    print("challenge:",re.findall(r"captcha|robot|verify|Access Denied",body[:1500],re.I)[:3])
    for n in net[:8]: print("JSON",n)
    
    try: pg.screenshot(path=f"res_{site}.png",timeout=10000)
    except Exception: pass
    open(f"res_{site}.txt","w",encoding="utf-8").write(body[:6000])
    pg.close(); b.close(); pw.stop()
if __name__=="__main__":
    s=sys.argv[1]; kw={}
    cfg={"omio":("https://www.omio.fr/",'input[placeholder^="De"]','input[placeholder^="Vers"]','button:has-text("Rechercher")'),
         "trainline":("https://www.thetrainline.com/fr","#jsf-origin-input","#jsf-destination-input",'button:has-text("Trouver des billets")'),"bbcbus":("https://www.blablacar.fr/bus",'input[name=fromInputValue]','input[name=toInputValue]','button[type=submit]:visible:has-text("Rechercher")'),
         "bahn":("https://www.bahn.de/",'input[name="quickFinderBasic-von"]','input[name="quickFinderBasic-nach"]','button:has-text("Suchen")')}[s]
    if s=="bahn": kw=dict(orig="Lyon",dest="Paris")
    run(s,*cfg,**kw)
