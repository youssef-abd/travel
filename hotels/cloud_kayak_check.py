"""What exactly is Kayak's /security/check from a cloud IP? Loads the Kayak hotel results link, then dumps: final URL, visible text, every iframe (src), script/sitekey hints, the HTML and a screenshot (res_check_*)."""
import json, os, re, time, sys
from scrapling.fetchers import StealthyFetcher
URL = "https://www.kayak.fr/hotels/lyon-c32643/2027-02-10/2027-02-12/2adults"
out = {}
def act(page):
    time.sleep(12)
    out["url"] = page.url
    out["text"] = (page.inner_text("body") or "")[:1500]
    out["frames"] = [{"url": f.url[:200], "name": f.name} for f in page.frames]
    html = page.content(); out["len"] = len(html)
    out["hints"] = {k: re.findall(p, html)[:4] for k, p in {
        "sitekey": r'(?:data-sitekey|sitekey|siteKey)["\'=: ]+([0-9A-Za-z_-]{20,})',
        "recaptcha": r'(recaptcha[^"\' <>]{0,60})', "hcaptcha": r'(hcaptcha[^"\' <>]{0,40})', "turnstile": r'(turnstile[^"\' <>]{0,40})',
        "px": r'(perimeterx|px-captcha|_px[A-Za-z0-9]*)', "datadome": r'(datadome[^"\' <>]{0,30})', "scripts": r'<script[^>]+src="([^"]{0,120})"'}.items()}
    open("res_check_page.html", "w", encoding="utf-8").write(html)
    try: page.screenshot(path="res_check_shot.png", timeout=10000)
    except Exception as e: out["shot_err"] = str(e)[:80]
r = StealthyFetcher.fetch(URL, headless=not os.environ.get("HOTELS_HEADFUL"), network_idle=False, timeout=120000, page_action=act)
out["status"] = r.status
json.dump(out, open("res_check.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("CHECK", json.dumps({k: out.get(k) for k in ("status", "url", "text", "frames", "hints")}, ensure_ascii=False)[:3500])
