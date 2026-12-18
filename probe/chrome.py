"""Shared: start/attach to a real Chrome on a private profile (never logged in) and return a page."""
import os, socket, subprocess, time
from playwright.sync_api import sync_playwright
PORT=9444
PROFILE=os.path.join(os.environ.get("LOCALAPPDATA",os.path.expanduser("~")),"travel-probe","chrome")
def up():
    try: socket.create_connection(("127.0.0.1",PORT),timeout=1).close(); return True
    except OSError: return False
def start(headless=False):
    if not up():
        os.makedirs(PROFILE,exist_ok=True)
        a=[r"C:\Program Files\Google\Chrome\Application\chrome.exe",f"--remote-debugging-port={PORT}",f"--user-data-dir={PROFILE}","--no-first-run","--window-size=1280,900","about:blank"]
        if headless: a.insert(1,"--headless=new")
        subprocess.Popen(a)
        for _ in range(20):
            if up(): break
            time.sleep(1)
def session():
    if os.environ.get("CLOUD"):
        pw=sync_playwright().start()
        b=pw.chromium.launch(channel="chrome",headless=False,args=["--window-size=1280,900"])
        ctx=b.new_context(locale="fr-FR",viewport={"width":1280,"height":900})
        return pw,b,ctx
    start()
    pw=sync_playwright().start(); b=pw.chromium.connect_over_cdp(f"http://127.0.0.1:{PORT}")
    return pw,b,b.contexts[0]
COOKIE=("Tout accepter","Accepter et fermer","Accepter","Accept all","Accept","J'accepte","Alle akzeptieren","OK")
def cookies(pg):
    for t in COOKIE:
        try:
            l=pg.get_by_role("button",name=t,exact=False).first
            if l.is_visible(timeout=800): l.click(timeout=2000); return t
        except Exception: pass
