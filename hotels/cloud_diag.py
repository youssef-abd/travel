"""Why does a source fail from the cloud? python cloud_diag.py kayak|trivago : logs every step (page title, visible text, response statuses and sizes) and saves screenshots as res_diag_*.png / res_diag_*.txt."""
import os, re, sys, time, json
from scrapling.fetchers import StealthyFetcher

which = sys.argv[1]; mode = "headful" if os.environ.get("HOTELS_HEADFUL") else "headless"
tag = f"res_diag_{which}_{mode}"; log = []; resp = []


def say(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); log.append(s)


def shot(page, name):
    try:
        page.screenshot(path=f"{tag}_{name}.png", timeout=10000)
    except Exception as e:
        say("screenshot failed", name, str(e)[:60])


def state(page, label):
    try:
        title = page.title()
    except Exception:
        title = "?"
    try:
        text = re.sub(r"\s+", " ", page.evaluate("() => document.body ? document.body.innerText : ''"))[:500]
    except Exception:
        text = "?"
    say(f"[{label}] url={page.url[:110]} title={title!r}"); say(f"[{label}] text={text!r}")
    shot(page, label)


def watch(page, domains):
    def on(r):
        try:
            if any(d in r.url for d in domains) and r.request.resource_type in ("xhr", "fetch", "document"):
                body = ""
                try:
                    body = r.text()
                except Exception:
                    pass
                resp.append((r.request.method, r.status, len(body), r.url[:120], body[:160].replace("\n", " ")))
        except Exception:
            pass
    page.on("response", on)


def kayak(page):
    watch(page, ["kayak.fr", "kayak.com"]); time.sleep(8); state(page, "k1_loaded")
    time.sleep(25); state(page, "k2_after25s")
    for r in resp:
        if re.search(r"poll|hotels|captcha|px|akam|challenge|bot|blocked", r[3], re.I):
            say("RESP", r)


def trivago(page):
    watch(page, ["trivago"]); time.sleep(8); state(page, "t1_home")
    for fr in page.frames:
        try:
            fr.locator("button:visible, a:visible, [role=button]:visible", has_text=re.compile("essentiels uniquement|essential cookies only|essential only", re.I)).first.click(timeout=3000); say("consent clicked"); break
        except Exception:
            pass
    time.sleep(2); state(page, "t2_consent")
    try:
        page.locator("#input-auto-complete").first.click(timeout=6000); page.keyboard.press("Control+A"); page.keyboard.type("Lyon", delay=180); time.sleep(4); say("typed city")
    except Exception as e:
        say("INPUT FAILED", str(e)[:120])
    state(page, "t3_typed")
    try:
        say("SUGGEST-DOM", json.dumps(page.evaluate("""() => {
            const out = [];
            const leaf = [...document.querySelectorAll('*')].filter(e => e.children.length === 0 && /(City|Ville) ·/.test(e.innerText || '')).slice(0, 2);
            for (const e of leaf) { const chain = []; let n = e; for (let i = 0; i < 6 && n; i++, n = n.parentElement) { const r = n.getBoundingClientRect(); chain.push([n.tagName, n.getAttribute('role') || '', n.getAttribute('data-testid') || '', n.id || '', Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height), (n.innerText || '').slice(0, 30).split(String.fromCharCode(10)).join('|')]); } out.push(chain); }
            out.push(['active', document.activeElement.tagName, document.activeElement.id, document.activeElement.getAttribute('role') || '']);
            return out; }"""))[:1800])
    except Exception as e:
        say("DOM dump failed", str(e)[:80])
    try:
        page.locator('li[data-testid="suggested-item"]').filter(has_text=re.compile("Lyon", re.I)).first.click(timeout=5000); say("clicked suggestion")
    except Exception as e:
        say("SUGGESTION CLICK FAILED", str(e)[:100]); page.keyboard.press("ArrowDown"); page.keyboard.press("Enter")
    time.sleep(2); state(page, "t3b_picked")
    cal = page.locator('[data-testid="calendar-button-next"]').count(); say("calendar open right after the city:", cal)

    def pick_days():
        for day in ("2027-02-10", "2027-02-12"):
            sel = f'[data-testid="valid-calendar-day-{day}"]'
            for _ in range(16):
                if page.locator(sel).count():
                    break
                try:
                    page.locator('[data-testid="calendar-button-next"]').first.click(timeout=3000); time.sleep(0.6)
                except Exception as e:
                    say("NEXT FAILED", str(e)[:100]); return
            try:
                page.locator(sel).first.click(timeout=4000); say("clicked", day)
            except Exception as e:
                say("DAY FAILED", day, str(e)[:100]); return

    def search():
        try:
            page.get_by_role("button", name=re.compile("Rechercher|Search", re.I)).first.click(timeout=5000); say("clicked search")
        except Exception as e:
            say("SEARCH BTN FAILED", str(e)[:120])
        time.sleep(10)
    if cal:
        pick_days(); state(page, "t4a_days_picked"); search()
    else:
        search(); pick_days()
    time.sleep(13); state(page, "t5_dated")
    for r in resp:
        if "graphql" in r[3] and not re.search(r"LogUserAction|accommodationImages|getAdvertiserDetails", r[3]):
            say("RESP", r[:4], r[4][:100])


url = {"kayak": "https://www.kayak.fr/hotels/Lyon-c32643/2027-02-10/2027-02-12/2adults", "trivago": "https://www.trivago.fr/"}[which]
act = {"kayak": kayak, "trivago": trivago}[which]
try:
    r = StealthyFetcher.fetch(url, headless=not os.environ.get("HOTELS_HEADFUL"), network_idle=False, solve_cloudflare=False, timeout=200000, page_action=act)
    say("fetch status", r.status)
except Exception as e:
    say("FETCH ERROR", type(e).__name__, str(e)[:200])
open(f"{tag}.txt", "w", encoding="utf-8").write("\n".join(log))
