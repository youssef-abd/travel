"""Run on the owner's PC (bbc_session.cmd) when BlaBlaCar says 'session expired' in the page.
Real Chrome opens blablacar.fr/bus, does one search, and the session (anonymous cookies + the request shape) is uploaded to the hosted page's private store.
If BlaBlaCar shows its slider / 'session suspendue', pass it BY HAND in the Chrome window: this script waits and never touches it."""
import json, os, re, sys, time, urllib.parse as U, urllib.request
from chrome import session, accept_cookies

HOST = "https://travelsearch-7ro.pages.dev"
KEYFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", ".access_key")
CHECK = re.compile(r"suspendue|captcha|v[ée]rif|slider|robot|DataDome", re.I)


def main():
    key = open(KEYFILE).read().strip()
    pw, b, ctx = session()
    for p in ctx.pages[1:]:
        try: p.close()
        except Exception: pass
    trips, sugg = [], []
    alle = []
    ctx.on("request", lambda r: alle.append(r.method + " " + r.url.split("?")[0]) if "blablacar" in r.url and r.resource_type in ("xhr", "fetch") else None)
    ctx.on("request", lambda r: trips.append(r) if "edge.blablacar.fr/trip/search" in r.url else sugg.append(r) if "edge.blablacar.fr" in r.url and re.search(r"suggest|autocomplete|place", r.url, re.I) else None)
    pg = ctx.new_page(); pg.goto("https://www.blablacar.fr/bus", wait_until="domcontentloaded"); time.sleep(5)
    t0 = time.time()
    while CHECK.search(pg.inner_text("body")[:800]) and time.time() - t0 < 240:
        print("BlaBlaCar is asking for a check in the Chrome window: please complete it there (waiting)..."); time.sleep(8)
    accept_cookies(pg); time.sleep(1)
    def close_consent():  # Didomi preferences panel can stay open over the form: close it with its own X (no consent click)
        for sel in ("button.didomi-popup-close", "[aria-label*='Fermer']", "[aria-label*='Close']", "#didomi-notice-agree-button"):
            try:
                x = pg.locator(sel + ":visible").first
                if x.count(): x.click(timeout=2000); time.sleep(1); return
            except Exception: pass
    close_consent()
    O = "[role=option], [role=listbox] li"
    for sel, txt in (("input[name=fromInputValue]", "Lyon"), ("input[name=toInputValue]", "Paris")):
        e = pg.locator(sel).first; e.click(force=True); e.press_sequentially(txt, delay=100); time.sleep(3)
        o = pg.locator(O)
        for i in range(o.count()):
            x = o.nth(i)
            if x.is_visible() and x.inner_text().strip().lower().startswith(txt.lower()): x.click(force=True); break
        time.sleep(1.5)
    close_consent()
    try: pg.locator("input[name=accomodation]").first.uncheck(force=True, timeout=2000)
    except Exception: pass
    try:
        pg.locator('button[type=submit]:visible:has-text("Rechercher")').first.click(force=True, timeout=8000); time.sleep(15)
    except Exception:
        shot = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".tmp", "bbc_fail.png")
        try: pg.screenshot(path=shot)
        except Exception: pass
        print("Search button not found. Page says:", re.sub(r"\s+", " ", pg.inner_text("body"))[:300]); b.close(); pw.stop(); sys.exit(1)
    t1 = time.time()  # a check can also appear on the RESULTS page: wait here for the owner to pass it by hand, never touch it
    while not trips and time.time() - t1 < 240:
        try: txt = pg.inner_text("body")[:1500]
        except Exception: break
        if CHECK.search(txt): print("BlaBlaCar shows a check on the results page: please pass it in the Chrome window (waiting)..."); time.sleep(8)
        else: break
    if not trips and pg.url.startswith("https://www.blablacar.fr/search?"):  # the results page sometimes only fires its search call when opened fresh
        p2 = ctx.new_page(); p2.goto(pg.url, wait_until="domcontentloaded"); time.sleep(15)
    if not trips:
        try: pg.screenshot(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".tmp", "bbc_fail.png"))
        except Exception: pass
        print("No search request seen. URL:", pg.url, "| page says:", re.sub(r"\s+", " ", pg.inner_text("body"))[:300], "| api calls:", sorted(set(alle))[-12:]); b.close(); pw.stop(); sys.exit(1)
    r = trips[-1]
    hdr = {k: v for k, v in r.headers.items() if k.lower() not in ("cookie", "host", "content-length")}
    ck = {c["name"]: c["value"] for c in ctx.cookies() if "blablacar" in c["domain"]}
    s = None  # the last autocomplete call for "Lyon": its URL with the typed text swapped for {q}
    for q in reversed(sugg):
        u = U.urlparse(q.url); qs = U.parse_qsl(u.query)
        hit = [k for k, v in qs if v.lower() == "lyon"]
        if hit:
            qs2 = [(k, "{q}" if k == hit[0] else v) for k, v in qs]
            s = {"url": U.urlunparse(u._replace(query=U.urlencode(qs2, safe="{}"))), "method": q.method}; break
    out = {"t": int(time.time()), "trip_url": r.url.split("?")[0], "trip_params": dict(U.parse_qsl(U.urlparse(r.url).query)), "headers": hdr, "cookies": ck, "suggest": s}
    req = urllib.request.Request(f"{HOST}/api/secret?name=bbc", data=json.dumps(out).encode(), method="POST", headers={"x-key": key, "content-type": "application/json", "user-agent": "travel-pc"})
    print("uploaded:", urllib.request.urlopen(req, timeout=30).read().decode()[:80], "| autocomplete call found:", bool(s))
    b.close(); pw.stop()


if __name__ == "__main__":
    main()
