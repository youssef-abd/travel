"""Trip jobs: a flexible-date search runs in the background and the page polls /api/job.
Stage 1 (scan, only when a range is longer than one day): Flixbus gives every day's lowest price in seconds, Rail Europe's page gives a 7-day price strip
for trains (one cloud job per window). Stage 2 (search): the cheapest days (3 per direction) are searched on every seller in parallel."""
import concurrent.futures as F
import datetime, threading, time, uuid

import cloud, flixbus

SELLERS = ["flixbus", *cloud.NAMES]  # Trainline joins later, only when the PC session is ready
DEEP = 3  # days searched per direction
POOL = F.ThreadPoolExecutor(max_workers=48)
JOBS = {}


def _days(a, b):
    a, b = datetime.date.fromisoformat(a), datetime.date.fromisoformat(b)
    if b < a:
        a, b = b, a
    return [(a + datetime.timedelta(n)).isoformat() for n in range((b - a).days + 1)]


def _src(name):
    return flixbus if name == "flixbus" else cloud.Source(name)


def start(o, d, out_a, out_b, ret_a=None, ret_b=None):
    dirs = {"out": (o, d, _days(out_a, out_b))}
    if ret_a:
        dirs["ret"] = (d, o, _days(ret_a, ret_b or ret_a))
    job = {"id": uuid.uuid4().hex[:10], "t": time.time(), "stage": "starting", "scan": {k: {} for k in dirs}, "deep": {}, "progress": {},
           "legs": {}, "done": False, "error": None, "lock": threading.Lock(), "cache": {}}
    JOBS[job["id"]] = job
    for k in [j for j, v in JOBS.items() if time.time() - v["t"] > 6 * 3600]:
        JOBS.pop(k, None)
    threading.Thread(target=_run, args=(job, dirs), daemon=True).start()
    return job["id"]


def snapshot(job_id):
    j = JOBS.get(job_id)
    if not j:
        return None
    with j["lock"]:
        return {k: j[k] for k in ("id", "stage", "scan", "deep", "progress", "legs", "done", "error")} | {"sellers": SELLERS, "elapsed": int(time.time() - j["t"])}


def _add_rows(job, key, src, rows):
    with job["lock"]:
        for r in rows:
            r["seller"] = src
        job["legs"].setdefault(key, []).extend(rows)


def _scan(job, dirs):
    """Lowest price per day. Flixbus for every day (fast), Rail Europe strips for trains (cloud, ~2 min)."""
    futs = {}
    for k, (o, d, days) in dirs.items():
        for day in days:
            futs[POOL.submit(flixbus.search, o, d, day)] = (k, day, "flixbus")
        # one Rail Europe window per 7 days, centred
        for mid in days[3::7] or days[:1]:
            futs[POOL.submit(cloud.search, "raileurope", o, d, mid, ["raileurope"])] = (k, mid, "raileurope")
    for f in F.as_completed(futs):
        k, day, src = futs[f]
        try:
            rows = f.result()
        except Exception as e:
            with job["lock"]:
                job["progress"].setdefault("scan " + src, {})["error"] = str(e)[:160]
            continue
        with job["lock"]:
            if src == "flixbus":
                job["cache"][(src, k, day)] = rows
                if rows:
                    job["scan"][k][day] = min(job["scan"][k].get(day, 1e9), min(r["price"] for r in rows))
            else:
                job["cache"][(src, k, day)] = [r for r in rows if r.get("mode") != "strip"]
                for r in rows:
                    if r.get("mode") == "strip":
                        dd = r["depart"][:10]
                        job["scan"][k][dd] = min(job["scan"][k].get(dd, 1e9), r["price"])


def _pick(days, lows):
    known = sorted([d for d in days if d in lows], key=lambda d: lows[d])[:DEEP]
    rest = [d for d in days if d not in known]
    return sorted(known + rest[: max(0, DEEP - len(known))])[:DEEP] if len(days) > DEEP else list(days)


def _run(job, dirs):
    try:
        if any(len(days) > 1 for _, _, days in dirs.values()):
            job["stage"] = "scan"
            _scan(job, dirs)
        job["stage"] = "search"
        tasks = []
        for k, (o, d, days) in dirs.items():
            job["deep"][k] = _pick(days, job["scan"][k]) if len(days) > 1 else list(days)
            for day in job["deep"][k]:
                for src in SELLERS:
                    tasks.append((k, o, d, day, src))
        for src in SELLERS:
            job["progress"][src] = {"total": sum(1 for t in tasks if t[4] == src), "done": 0, "rows": 0, "error": None}

        def one(t):
            k, o, d, day, src = t
            key = f"{k}|{day}"
            try:
                rows = job["cache"].get((src, k, day))
                if rows is None:
                    rows = _src(src).search(o, d, day)
                rows = [r for r in rows if r.get("mode") != "strip"]
                _add_rows(job, key, src, [dict(r) for r in rows])
                with job["lock"]:
                    job["progress"][src]["rows"] += len(rows)
            except Exception as e:
                with job["lock"]:
                    job["progress"][src]["error"] = str(e)[:160]
                    job["progress"][src].setdefault("fail", []).append(day)
            finally:
                with job["lock"]:
                    job["progress"][src]["done"] += 1

        list(F.as_completed([POOL.submit(one, t) for t in tasks]))
        job["stage"] = "done"
    except Exception as e:
        job["error"] = str(e)[:300]
    finally:
        job["done"] = True
