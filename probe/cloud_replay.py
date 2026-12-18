"""Replay a captured request (url, headers, cookies, body) from this machine, to see whether the session works from another IP."""
import json, os, re, sys
from curl_cffi import requests as C
for name in ("TL_CAPTURE", "BBC_CAPTURE"):
    raw = os.environ.get(name)
    if not raw:
        print(name, "missing"); continue
    c = json.loads(raw)
    if c["method"] == "POST":
        x = C.post(c["url"], data=c["body"], headers=c["headers"], cookies=c["cookies"], impersonate="chrome", timeout=40)
    else:
        x = C.get(c["url"], headers=c["headers"], cookies=c["cookies"], impersonate="chrome", timeout=40)
    t = x.text
    pr = re.findall(r'"(?:amount|price|price_amount)"\s*:\s*"?([0-9.]+)', t)[:6]
    print(f"{name:12} status={x.status_code} len={len(t)} prices={pr} head={t[:110]!r}", flush=True)
