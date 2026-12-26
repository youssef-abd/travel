"""A/B probe (2026-12-27): do Travel's cloud adapters get further when Scrapling drives the REAL Chrome (real_chrome=True)?
  python probe/real_chrome_probe.py base|real
base = adapters exactly as they run today. real = same adapters with real_chrome=True injected and solve_cloudflare forced OFF (Travel's rule: nothing is ever clicked on a challenge).
Runs: sncf and omio adapters (Lyon -> Paris), a Trainline results deep link (journey-search call status), the BlaBlaCar bus page. Stops at any check page, never clicks one. Counts and status words only."""
import importlib, re, sys, time, traceback
sys.path.insert(0, "cloud")
from scrapling.fetchers import StealthyFetcher

mode = sys.argv[1]
if mode == "real":
    _orig = StealthyFetcher.fetch

    def _patched(*a, **k):
        k["real_chrome"] = True
        k["solve_cloudflare"] = False
        return _orig(*a, **k)
    StealthyFetcher.fetch = _patched

DATE = "2027-02-10"
BLOCK = re.compile(r"temporarily restricted|temporairement restreint|you have been blocked|captcha-delivery|verify you are human|just a moment|robot", re.I)


def adapter(name):
    t = time.time()
    try:
        rows, text = importlib.import_module(name).search("Lyon", "Paris", DATE)
        print(f"PROBE {mode} {name} rows={len(rows)} blockword={bool(BLOCK.search(text[:3000]))} ({round(time.time()-t)}s)", flush=True)
    except Exception as e:
        print(f"PROBE {mode} {name} ERROR {type(e).__name__}: {re.sub(r'[^ -~]', '?', str(e))[:140]} ({round(time.time()-t)}s)", flush=True)


def page_probe(label, url, wait=14, watch=None):
    seen = {}

    def act(page):
        if watch:
            page.on("response", lambda r: seen.__setitem__(r.url.split("?")[0][-40:], r.status) if watch in r.url else None)
        page.wait_for_timeout(wait * 1000)
    t = time.time()
    try:
        kw = dict(headless=False, solve_cloudflare=False, network_idle=False, timeout=120000, page_action=act)
        if mode == "real":
            kw["real_chrome"] = True
        r = StealthyFetcher.fetch(url, **kw) if mode == "base" else StealthyFetcher.fetch(url, headless=False, network_idle=False, timeout=120000, page_action=act)
        html = r.html_content
        title = re.sub(r"[^ -~]", "?", (r.css("title")[0].get_all_text() if r.css("title") else ""))[:50]
        print(f"PROBE {mode} {label} status={r.status} len={len(html)} title={title!r} blockword={bool(BLOCK.search(html[:6000]))} watched={seen} ({round(time.time()-t)}s)", flush=True)
    except Exception as e:
        print(f"PROBE {mode} {label} ERROR {type(e).__name__}: {re.sub(r'[^ -~]', '?', str(e))[:120]}", flush=True)


for a in ("sncf", "omio"):
    adapter(a)
page_probe("trainline", f"https://www.thetrainline.com/book/results?journeySearchType=single&origin=urn%3Atrainline%3Ageneric%3Aloc%3A4676&destination=urn%3Atrainline%3Ageneric%3Aloc%3A4924&outwardDate={DATE}T08%3A00%3A00&outwardDateType=departAfter&passengers%5B%5D=1990-01-01&lang=fr", watch="journey-search")
page_probe("blablacar_bus", "https://www.blablacar.fr/bus", wait=8)
