"""Client of the Worker's per-source circuit breaker (web/functions/api/_health.js). Never raises: if the Worker cannot be reached everything is allowed.
   status() -> {src: {mode: ok|paused|probe, until, kind, reason, ...}}      report(src, ok, error=None)
Prints nothing (public logs)."""
import json, os, time, urllib.request


def _call(path, body=None):
    req = urllib.request.Request(os.environ["HOSTED_URL"].rstrip("/") + path, data=json.dumps(body).encode() if body is not None else None, method="POST" if body is not None else "GET",
                                 headers={"x-runner": os.environ["RUNNER_SECRET"], "content-type": "application/json", "user-agent": "travel-runner"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def status():
    try:
        return _call("/api/health").get("sources", {})
    except Exception:
        return {}


def report(src, ok, error=None):
    try:
        _call("/api/health", {"src": src, "ok": bool(ok), "error": None if ok else str(error)[:200]})
    except Exception:
        pass


def when(until):
    """'in 3 h' / 'in 40 min' for a pause shown to the owner"""
    if not until:
        return "until you act"
    m = max(1, round((until - time.time()) / 60))
    return f"in {m} min" if m < 90 else f"in {round(m / 60)} h"
