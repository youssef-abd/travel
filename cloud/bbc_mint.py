"""Mint an anonymous BlaBlaCar session on a cloud runner, so the cloud no longer depends on the owner's PC capture (owner decision 2026-12-27, BlaBlaCar only).
A patched Firefox (invisible-playwright, installed in the workflow only, PolyForm Noncommercial: personal use) opens blablacar.fr/bus, fills the form like a person
and does one search. The request it makes is copied (headers, cookies, place-search call) in the same JSON shape app/bbc_session.py uploads, plus impersonate="firefox"
(the TLS fingerprint of the replay must agree with the browser that minted the session: chrome + these cookies got 403).
Rules: nothing is ever clicked or solved on a check (if one shows, raise BLOCKED and let the circuit breaker cool down); cookie panel only through its own reject/close control."""
import re, time, urllib.parse as U

# explicit block phrases only: a plain "vérifié" (verified reviews) on a normal results page must not count as a check
CHECK = re.compile(r"session suspendue|captcha|slide to|faites glisser|je ne suis pas un robot|are you a person|datadome|v[ée]rification de s[ée]curit[ée]|access denied", re.I)
DROP = {"host", "cookie", "content-length", "accept-encoding", "connection"}


def _consent(pg):
    for sel in ("#didomi-notice-disagree-button", "button.didomi-popup-close", "[aria-label*='Fermer']", "[aria-label*='Close']"):
        try:
            x = pg.locator(sel + ":visible").first
            if x.count():
                x.click(timeout=2000)
                time.sleep(1)
                return
        except Exception:
            pass


def _diag(pg):
    """What the page shows, for the error message only (url path, hosts of its iframes, first words of the text)."""
    try:
        frames = sorted({U.urlparse(f.url).netloc for f in pg.frames if f.url.startswith("http")})
        txt = re.sub(r"\s+", " ", pg.inner_text("body"))[:160]
        return f"[{U.urlparse(pg.url).path[:30]} | frames {','.join(frames)[:90]} | {txt}]"
    except Exception:
        return "[no diag]"


def _check(pg, where):
    try:  # DataDome puts its check in an iframe from its own domain
        hit = next((f.url for f in pg.frames if re.search(r"captcha-delivery|datadome", f.url, re.I)), None)
        txt = pg.inner_text("body")[:900]
    except Exception:
        return
    m = CHECK.search(txt) if not hit else None
    if hit or m:
        raise RuntimeError(f"BLOCKED: BlaBlaCar shows a check ({where}, {'DataDome frame' if hit else repr(m.group(0))}) to this runner; nothing is clicked " + _diag(pg))


def _fill(pg, testid, city):
    e = pg.locator(f'input[data-testid="{testid}"]').first
    try:
        e.click(timeout=10000)
    except Exception as ex:
        # "the event would have landed elsewhere (<iframe ...>)": a frame sits over the form. If it is a check, say so as a block (nothing is clicked); else keep the real error
        _check(pg, "search form covered")
        raise RuntimeError("BlaBlaCar: the search field is covered by something that is not a known check " + _diag(pg) + " | " + str(ex)[:160])
    e.press_sequentially(city, delay=120)
    time.sleep(3)
    opts = pg.locator('[role="option"]')
    if not opts.count():
        raise LookupError(f"BlaBlaCar: no place suggestions for '{city}'")
    first = opts.first
    if city.lower().split()[0] not in (first.inner_text() or "").lower():
        raise LookupError(f"BlaBlaCar: unknown city '{city}'")
    first.click(timeout=5000)
    time.sleep(1.5)


def mint(origin="Lyon", dest="Paris", log=lambda m: None):
    from invisible_playwright import InvisiblePlaywright
    trips, sugg = [], []
    with InvisiblePlaywright(seed=int(time.time()) % 100000) as browser:
        pg = browser.new_page()
        try:
            return _mint(pg, origin, dest, log, trips, sugg)
        except Exception as e:
            if "[" not in str(e)[-200:]:
                raise type(e)(str(e)[:150] + " " + _diag(pg)) from None
            raise


def _mint(pg, origin, dest, log, trips, sugg):
    if True:
        pg.on("request", lambda r: trips.append(r) if "edge.blablacar.fr/trip/search" in r.url else
              sugg.append(r) if "edge.blablacar.fr" in r.url and re.search(r"suggest|autocomplete|place", r.url, re.I) else None)
        pg.goto("https://www.blablacar.fr/bus", wait_until="domcontentloaded", timeout=60000)
        time.sleep(5)
        _check(pg, "home page")
        _consent(pg)
        field = 'input[data-testid="e2e-search-departure"]'
        for attempt in (1, 2):  # the form sometimes has not rendered yet (seen once on 2026-12-30): wait, then reload once
            try:
                pg.wait_for_selector(field, state="visible", timeout=25000)
                break
            except Exception:
                _check(pg, "home page (no form)")
                if attempt == 2:
                    raise RuntimeError("BlaBlaCar: the search form never appeared (" + _diag(pg) + ")")
                pg.goto("https://www.blablacar.fr/bus", wait_until="domcontentloaded", timeout=60000)
                time.sleep(4)
                _consent(pg)
        _fill(pg, "e2e-search-departure", origin)
        _fill(pg, "e2e-search-arrival", dest)
        _consent(pg)
        try:  # ticked by default: if left ticked, Rechercher sends you to Booking.com
            pg.locator('input[name="accomodation"]').first.uncheck(force=True, timeout=2000)
        except Exception:
            pass
        pg.get_by_role("button", name="Rechercher", exact=True).first.click(timeout=10000)
        t0 = time.time()
        while not trips and time.time() - t0 < 40:
            _check(pg, "results page")
            time.sleep(2)
        if not trips:
            raise RuntimeError("BlaBlaCar: the search made no trip request (page: " + re.sub(r"\s+", " ", pg.inner_text("body"))[:120] + ")")
        r = trips[-1]
        hdr = {k: v for k, v in r.all_headers().items() if k.lower() not in DROP}
        ck = {c["name"]: c["value"] for c in pg.context.cookies() if "blablacar" in c["domain"]}
        s = None  # the place-search call typed for the departure city, with the text swapped for {q}
        for q in reversed(sugg):
            u = U.urlparse(q.url)
            qs = U.parse_qsl(u.query)
            hit = [k for k, v in qs if v.lower() == origin.lower()]
            if hit:
                s = {"url": U.urlunparse(u._replace(query=U.urlencode([(k, "{q}" if k == hit[0] else v) for k, v in qs], safe="{}"))), "method": q.method}
                break
        log(f"minted: {len(ck)} cookies, suggest call {'found' if s else 'missing'}")
        return {"t": int(time.time()), "trip_url": r.url.split("?")[0], "trip_params": dict(U.parse_qsl(U.urlparse(r.url).query)), "headers": hdr,
                "cookies": ck, "suggest": s, "impersonate": "firefox", "minted": True, "pair": [origin.lower(), dest.lower()]}
