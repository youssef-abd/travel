import sys,time,json
from chrome import *
site=sys.argv[1]; url=sys.argv[2]
pw,b,ctx=session(); pg=ctx.new_page()
pg.goto(url,wait_until="domcontentloaded",timeout=45000); time.sleep(5)
print("cookie click:",cookies(pg)); time.sleep(2)
pg.screenshot(path=f"shot_{site}.png")
print(pg.title())
print(json.dumps(pg.evaluate("()=>[...document.querySelectorAll('input,button[type=submit],[role=combobox]')].slice(0,25).map(e=>[e.tagName,e.type,e.name,e.id,e.placeholder||e.getAttribute('aria-label')||e.innerText?.slice(0,30),e.getAttribute('data-test')||e.getAttribute('data-testid')])"),ensure_ascii=False))
pg.close(); b.close(); pw.stop()
