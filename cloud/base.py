"""Shared helpers for the cloud adapters (run in GitHub Actions with Scrapling's stealth browser)."""
import datetime, re, time
from scrapling.fetchers import StealthyFetcher

CONSENT = ("Accepter et fermer", "Tout accepter", "Accepter", "Agree and close", "Accept all", "OK")


def fetch(url, action, timeout=230000, solve_cf=True):
    """Scrapling swallows exceptions raised inside page_action, so catch them here and re-raise after the fetch."""
    err = []

    def safe(page):
        try:
            page.set_default_timeout(25000)  # a click that cannot find its target must fail in seconds, not at the 230 s page timeout
            action(page)
        except Exception as e:
            import traceback
            err.append(f"{type(e).__name__}: {str(e)[:200]}"); print(traceback.format_exc()[-700:], flush=True)
            try: page.screenshot(path="res_error.png", timeout=8000)
            except Exception: pass

    r = StealthyFetcher.fetch(url, headless=False, solve_cloudflare=solve_cf, network_idle=False, timeout=timeout, page_action=safe)
    if err:
        raise RuntimeError(err[0])
    return r


def consent(page, labels=CONSENT):
    for t in labels:
        try:
            page.get_by_text(t, exact=True).first.click(timeout=1800)
            return t
        except Exception:
            pass
    return None


def norm(text):
    """Page text with line breaks turned into ' | ' and non-breaking spaces into spaces, so regexes see one flat line."""
    return re.sub(r"\s*\n\s*", " | ", text.replace("\xa0", " ").replace("\u202f", " ").strip())


def num(s):
    return float(re.sub(r"[^\d,.]", "", s).replace(",", "."))


def minutes(s):
    h = re.search(r"(\d+)\s*h", s); m = re.search(r"(\d+)\s*min", s)
    return (int(h.group(1)) if h else 0) * 60 + (int(m.group(1)) if m else 0)


def stamp(date, hhmm, add_min=0):
    t = datetime.datetime.fromisoformat(f"{date}T{hhmm}") + datetime.timedelta(minutes=add_min)
    return t.strftime("%Y-%m-%dT%H:%M")
