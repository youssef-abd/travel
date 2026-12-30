"""THROWAWAY (2026-12-30): why does Omio sometimes answer missing_param departure_fk? Prints the form state at submit time and the page it lands on. Generic cities only."""
import datetime, sys, time, re
sys.path.insert(0, "../cloud")
from base import consent, fetch, norm
import omio

o, d = omio.IDS[omio._key("Lyon")], omio.IDS[omio._key("Paris")]
date = (datetime.date.today() + datetime.timedelta(days=12)).isoformat()
log = []


def act(page):
    time.sleep(5); consent(page); time.sleep(1)
    page.wait_for_selector("input[name=departure_fk]", state="attached", timeout=40000)
    FORM = """() => { const f = document.querySelector('input[name=departure_fk]').form;
      return {action: f.action, method: f.method, n: document.querySelectorAll('input[name=departure_fk]').length,
              forms: document.forms.length,
              inputs: [...f.elements].map(e => [e.name, e.type, (e.value || '').slice(0, 24), e.disabled ? 'dis' : ''])} }"""
    log.append("before " + str(page.evaluate(FORM)))
    args = [o, d, datetime.date.fromisoformat(date).strftime("%d/%m/%Y")]
    FILL = """([o, d, date]) => { const q = n => document.querySelector('input[name=' + n + ']');
      q('departure_fk').value = o; q('arrival_fk').value = d; q('departure_date').value = date;
      const t = q('travel_mode'); if (t) t.value = 'train'; return true }"""
    page.evaluate(FILL, args)
    time.sleep(2)
    log.append("after fill+2s " + str(page.evaluate(FORM)))
    sent = []
    page.on("request", lambda r: sent.append((r.method, r.url[:160], (r.post_data or "")[:200])) if "omio" in r.url and ("search" in r.url or r.method == "POST") else None)
    page.evaluate("() => HTMLFormElement.prototype.submit.call(document.querySelector('input[name=departure_fk]').form)")
    time.sleep(14)
    pg = page.context.pages[-1]
    log.append("requests " + str(sent[:4]))
    log.append("landed " + pg.url[:200])
    log.append("body " + norm(pg.inner_text("body"))[:240])


try:
    fetch("https://www.omio.fr/", act)
except Exception as e:
    log.append("EXC " + str(e)[:300])
for l in log:
    print(l, flush=True)
