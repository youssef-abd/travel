"""Shared helpers for the cloud adapters (run in GitHub Actions with Scrapling's stealth browser)."""
import datetime, re, time
from scrapling.fetchers import StealthyFetcher

CONSENT = ("Accepter et fermer", "Tout accepter", "Accepter", "Agree and close", "Accept all", "OK")


def fetch(url, action, timeout=230000):
    return StealthyFetcher.fetch(url, headless=False, solve_cloudflare=True, network_idle=False, timeout=timeout, page_action=action)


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
