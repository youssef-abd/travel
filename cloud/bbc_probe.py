"""THROWAWAY probe (delete after the test): mint on a runner, replay, and check the place-search call for other cities. Prints counts only (public repo)."""
import sys, datetime, re
from curl_cffi import requests as C
import bbc_mint, blablacar


def run(o, d, others):
    s = bbc_mint.mint(o, d, log=print)
    day = (datetime.date.today() + datetime.timedelta(days=9)).isoformat()
    p = dict(s["trip_params"])
    p["departure_date"] = day
    r = C.get(s["trip_url"], params=p, headers=s["headers"], cookies=s["cookies"], impersonate="firefox", timeout=40)
    print(f"REPLAY {o}-{d}: status={r.status_code} trips={len(blablacar.parse(r.json(), day, 'x')) if r.status_code == 200 else -1}")
    if s.get("suggest"):
        for c in others:
            u = s["suggest"]["url"].replace("{q}", c)
            rr = C.get(u, headers=s["headers"], cookies=s["cookies"], impersonate="firefox", timeout=30)
            print(f"SUGGEST {c}: status={rr.status_code} ids={len(re.findall(r'eyJ[A-Za-z0-9_-]{20,}', rr.text))}")


try:
    run(sys.argv[1], sys.argv[2], sys.argv[3:])
except Exception as e:
    print("FAIL", type(e).__name__, str(e)[:420])
