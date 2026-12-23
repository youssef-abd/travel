"""Cloud sellers: one GitHub Actions run (workflow search.yml) searches them all in parallel; each seller's rows are read as its job finishes. Needs the `gh` CLI logged in."""
import json, os, shutil, subprocess, tempfile, threading, time, uuid
from curl_cffi import requests as C

REPO = "youssef-abd/travel"
NAMES = ["opodo", "govoyages", "trainpal", "tictactrip", "trenitalia", "raileurope", "omio", "ouigo", "sncf", "bahn", "checkmybus", "edreams", "skyscanner", "kiwi", "tripcom", "bookingflights", "ryanair"]
_runs, _glock, _rate = {}, threading.Lock(), {}


def _gh(*a, timeout=120):
    p = subprocess.run(["gh", *a], capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError(f"gh {a[0]} {a[1] if len(a) > 1 else ''}: {(p.stderr or p.stdout)[:200]}")
    return p.stdout


def _usd_eur():
    if "r" not in _rate or time.time() - _rate["t"] > 6 * 3600:
        try:
            _rate["r"] = float(C.get("https://api.frankfurter.app/latest?from=USD&to=EUR", timeout=15).json()["rates"]["EUR"])
        except Exception:
            _rate["r"] = _rate.get("r", 0.85)
        _rate["t"] = time.time()
    return _rate["r"]


def _run(o, d, date, names=None):
    names = list(names or NAMES)
    key = (o.lower(), d.lower(), date, tuple(names))
    with _glock:
        r = _runs.get(key)
        if r and time.time() - r["t"] < 900:
            return r
        tag = "p" + uuid.uuid4().hex[:8]
        _gh("workflow", "run", "search.yml", "-R", REPO, "-f", f"from={o}", "-f", f"to={d}", "-f", f"date={date}", "-f", f"tag={tag}", "-f", "sources=" + ",".join(names))
        rid = None
        for _ in range(20):
            time.sleep(3)
            for x in json.loads(_gh("run", "list", "-R", REPO, "--workflow", "search.yml", "--limit", "10", "--json", "databaseId,displayTitle")):
                if tag in x["displayTitle"]:
                    rid = x["databaseId"]
            if rid:
                break
        if not rid:
            raise RuntimeError("GitHub did not start the search run")
        r = _runs[key] = {"id": rid, "t": time.time(), "got": {}, "lock": threading.Lock()}
        return r


def _norm(rows):
    for x in rows:
        if x.get("currency") == "USD":
            x["price"] = round(x["price"] * _usd_eur(), 2); x["label"] += " (USD, converted)"
            if x.get("source") == "Rail Europe": x["link"] = "https://www.raileurope.com/fr"
        x.pop("currency", None)
    return rows


def search(source, o, d, date, names=None):
    r = _run(o, d, date, names)
    end = time.time() + 900
    while time.time() < end:
        with r["lock"]:
            if source in r["got"]:
                break
            jobs = json.loads(_gh("run", "view", str(r["id"]), "-R", REPO, "--json", "jobs"))["jobs"]
            job = next((j for j in jobs if j["name"] == source), None)
            if job and job["status"] == "completed":
                tmp = tempfile.mkdtemp(prefix="travel-")
                try:
                    _gh("run", "download", str(r["id"]), "-R", REPO, "-n", f"res-{source}", "-D", tmp)
                    r["got"][source] = json.load(open(os.path.join(tmp, f"out_{source}.json"), encoding="utf-8"))
                except Exception as e:
                    r["got"][source] = {"error": f"no result file ({str(e)[:120]})"}
                finally:
                    shutil.rmtree(tmp, ignore_errors=True)
                break
        time.sleep(7)
    res = r["got"].get(source)
    if res is None:
        raise TimeoutError("cloud search took too long")
    if res.get("error"):
        raise RuntimeError(res["error"])
    return _norm(res["rows"])


class Source:
    def __init__(self, name): self.name = name
    def search(self, o, d, date): return search(self.name, o, d, date)
