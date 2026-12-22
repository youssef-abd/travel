"""Probe Tictactrip and Trenitalia France homepages: forms, links, API calls, screenshots. No searches."""
import json, re, sys, time
from scrapling.fetchers import StealthyFetcher

def run(tag, url):
    calls = []
    def act(page):
        def on_resp(r):
            if r.request.resource_type in ("xhr", "fetch"):
                try: body = r.text()
                except Exception: body = ""
                calls.append({"url": r.url, "status": r.status, "post": (r.request.post_data or "")[:400], "len": len(body), "body": body[:30000]})
        page.on("response", on_resp)
        time.sleep(9)
        for t in ("Tout accepter", "Accepter", "Accepter et fermer", "Accept all", "OK", "Tout refuser"):
            try: page.get_by_text(t, exact=True).first.click(timeout=1200); print(tag, "consent", t, flush=True); break
            except Exception: pass
        time.sleep(3)
        print(tag, "URL", page.url, flush=True)
        print(tag, "INPUTS", json.dumps(page.evaluate("() => [...document.querySelectorAll('input,button,select,[role=combobox]')].slice(0,40).map(e => [e.tagName, e.id, e.name, e.placeholder, e.getAttribute('aria-label'), (e.innerText||'').slice(0,30)])"), ensure_ascii=False), flush=True)
        print(tag, "LINKS", json.dumps(page.evaluate("() => [...new Set([...document.querySelectorAll('a[href]')].map(a => a.href))].filter(h => /search|result|resultat|booking|acheter|biglietti|reserv|ticket|voyage|train/i.test(h)).slice(0,40)"), ensure_ascii=False), flush=True)
        print(tag, "TEXT", page.inner_text("body")[:700].replace("\n", " | "), flush=True)
        page.screenshot(path=f"res_{tag}.png")
    try:
        StealthyFetcher.fetch(url, headless=False, solve_cloudflare=True, network_idle=False, timeout=120000, page_action=act)
    except Exception as e:
        print(tag, "ERR", str(e)[:250], flush=True)
    for i, c in enumerate(calls):
        print(tag, "CALL", i, c["status"], c["len"], c["url"][:150], "POST", c["post"][:120], flush=True)
        open(f"res_{tag}_c{i}.json", "w", encoding="utf-8").write(json.dumps(c, ensure_ascii=False))

run("tt", "https://www.tictactrip.eu/")
run("tn", "https://trenitalia.fr/")
