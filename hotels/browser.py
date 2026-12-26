"""Shared stealth-browser helper for the hotel sources that need a real browser (Booking, Agoda, Trip.com, Kayak). LOCAL ONLY so far (PC); never tested from a cloud IP.
Rules (same as Travel/CLAUDE.md): one page open per search, never click a captcha / puzzle (a block is reported as BLOCKED and the run stops), consent banners are left alone."""
import time


def capture(url, match=(), wait=25, scrolls=0, until=None):
    """Open `url` once. Returns (page_html, hits): hits = [(url, post_data, body)] of every XHR/fetch answer whose URL contains one of `match`.
    Waits up to `wait` s (stops early when until(hits) is true), then scrolls `scrolls` times (lazy lists) giving each scroll 4 s."""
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
            time.sleep(6)
            while time.time() - t0 < wait and not (until and until(hits)):
                time.sleep(2)
            for _ in range(scrolls):
                page.mouse.wheel(0, 2600); time.sleep(4)
            time.sleep(2)
            state["html"] = page.content()
        except Exception as e:  # Scrapling swallows errors raised inside page_action
            state["err"] = f"{type(e).__name__}: {str(e)[:150]}"

    r = StealthyFetcher.fetch(url, headless=True, network_idle=False, solve_cloudflare=False, timeout=200000, page_action=act)
    if r.status != 200:
        raise RuntimeError(f"HTTP {r.status}")
    if state["err"] and not hits and not state["html"]:
        raise RuntimeError(state["err"])
    return state["html"] or r.html_content, hits
