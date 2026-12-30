"""Shared stealth-browser helper for the hotel sources that need a real browser (Booking, Agoda, Trip.com, Kayak). LOCAL ONLY so far (PC); never tested from a cloud IP.
Rules (same as Travel/CLAUDE.md): one page open per search, never click a captcha / puzzle (a block is reported as BLOCKED and the run stops), consent banners are left alone."""
import os, time


def capture(url, match=(), wait=25, scrolls=0, until=None, essential_cookies=None, cloudflare=False, after=None, headful=None, pump=False):
    """Open `url` once. Returns (page_html, hits): hits = [(url, post_data, body)] of every XHR/fetch answer whose URL contains one of `match`.
    `headful=False` forces the hidden browser even when HOTELS_HEADFUL=1 (Lastminute: hidden 5/5 on the cloud, visible 3/5). `cloudflare=True` lets Scrapling pass a Cloudflare 'checking your browser' page (nothing else is solved). `essential_cookies` = regex of the 'essential cookies only' / 'reject' button of the site's cookie overlay: the VISIBLE match is clicked (in the page or its frames) so the overlay stops
    covering the page; never 'accept all'. `after(page, hits)` runs once the first results are in (e.g. click the page 2, 3... buttons). Waits up to `wait` s (stops early when until(hits) is true), then scrolls `scrolls` times (lazy lists) giving each scroll 4 s."""
    from scrapling.fetchers import StealthyFetcher
    hits, state = [], {"html": "", "err": None}

    def act(page):
        def on(r):
            try:
                if r.request.resource_type in ("xhr", "fetch") and any(m in r.url for m in match):
                    hits.append((r.url, r.request.post_data or "", r.text()))
            except Exception:
                pass
        try:
            page.on("response", on)
            t0 = time.time()
            nap = (lambda sec: page.wait_for_timeout(int(sec * 1000))) if pump else time.sleep  # pump=True waits through Playwright, so the page's answers reach on() while we wait (a bare sleep delivers them all at the next Playwright call). Measured 2026-12-30: Lastminute 2/2 in <45 s with it; Trip.com got no list at all with it, so it is opt-in
            nap(6)
            if essential_cookies:
                import re
                for fr in page.frames:
                    try:
                        fr.locator("button:visible, a:visible, [role=button]:visible", has_text=re.compile(essential_cookies, re.I)).first.click(timeout=3000); break
                    except Exception:
                        pass
            while time.time() - t0 < wait and not (until and until(hits)):
                nap(2)
            if after:
                after(page, hits)
            for _ in range(scrolls):
                page.mouse.wheel(0, 2600); nap(4)
            nap(2)
            state["html"] = page.content()
        except Exception as e:  # Scrapling swallows errors raised inside page_action
            state["err"] = f"{type(e).__name__}: {str(e)[:150]}"

    r = StealthyFetcher.fetch(url, headless=not (os.environ.get("HOTELS_HEADFUL") and headful is not False), network_idle=False, solve_cloudflare=cloudflare, timeout=200000, page_action=act)
    if r.status != 200:
        title = (__import__("re").findall(r"<title>(.*?)</title>", r.html_content or "", __import__("re").S) or [""])[0][:60]
        raise RuntimeError(f"HTTP {r.status} {title}".strip())
    if state["err"] and not hits and not state["html"]:
        raise RuntimeError(state["err"])
    return state["html"] or r.html_content, hits
