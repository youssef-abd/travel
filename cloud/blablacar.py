"""BlaBlaCar from a cloud runner: its pages show a captcha to datacenter IPs, so this replays an anonymous browser session. Order (cloud first, owner's rule 2026-12-27):
1. the session a runner minted itself (secret 'bbc_runner'), 2. the session captured on the owner's PC (secret 'bbc', app/bbc_session.py), 3. a fresh mint on this runner
(cloud/bbc_mint.py, patched Firefox, never touches a check), stored as 'bbc_runner' for the next runs. A session carries the TLS fingerprint to replay with ('impersonate')."""
import datetime, json, os, re, urllib.parse as U, urllib.request
from curl_cffi import requests as C


class Expired(LookupError):
    pass


def _secret(name):
    req = urllib.request.Request(os.environ["HOSTED_URL"].rstrip("/") + "/api/secret?name=" + name, headers={"x-runner": os.environ["RUNNER_SECRET"], "user-agent": "travel-runner"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=30))
    except Exception:
        return None


def _store(s):
    try:
        req = urllib.request.Request(os.environ["HOSTED_URL"].rstrip("/") + "/api/secret?name=bbc_runner", data=json.dumps(s).encode(), method="POST",
                                     headers={"x-runner": os.environ["RUNNER_SECRET"], "content-type": "application/json", "user-agent": "travel-runner"})
        urllib.request.urlopen(req, timeout=30).read()
    except Exception:
        pass  # a session that was not saved is simply minted again next time


def _imp(s):
    return s.get("impersonate", "chrome")


def _place(s, text):
    sg = s.get("suggest")
    if not sg:
        raise LookupError("BlaBlaCar: the saved session has no place-search call. Run bbc_session.cmd again")
    url = sg["url"].replace("{q}", U.quote(text))
    r = C.get(url, headers=s["headers"], cookies=s["cookies"], impersonate=_imp(s), timeout=30)
    if r.status_code in (401, 403):
        raise Expired("BlaBlaCar session expired")
    for tok in re.findall(r"eyJ[A-Za-z0-9_\-+/=%]{20,}", r.text):  # place ids are base64 json {"i": "<google id>", ...}
        return U.unquote(tok)
    raise LookupError(f"BlaBlaCar: no place found for '{text}'")


MAXPAGES = 5


def _pages(s, p, date, link, carpool):
    """All pages of one supply (BUS or CARPOOLING): a page holds about 10 trips, the answer names the next one in pagination.next_cursor."""
    rows, cur = [], None
    for _ in range(MAXPAGES):
        q = dict(p)
        if carpool:
            q["supply"] = "CARPOOLING"
        if cur:
            q["from_cursor"] = cur
        r = C.get(s["trip_url"], params=q, headers=s["headers"], cookies=s["cookies"], impersonate=_imp(s), timeout=40)
        if r.status_code in (401, 403) or "captcha" in r.text[:400].lower():
            if rows:
                break  # keep what the earlier pages gave
            raise Expired("BlaBlaCar session expired")
        r.raise_for_status()
        j = r.json()
        page = parse(j, date, link, carpool)
        rows += page
        nxt = ((j.get("results_content") or {}).get("results") or {}).get("pagination", {}).get("next_cursor")
        if not page or not nxt or nxt == cur:
            break
        cur = nxt
    return rows


def _mint(origin, dest):
    try:
        import bbc_mint
    except Exception:
        raise LookupError("BlaBlaCar: no usable session and the runner mint is not installed here")
    s = bbc_mint.mint(origin, dest)
    _store(s)
    return s


def search(origin, dest, date):
    last = None
    for name in ("bbc_runner", "bbc"):
        s = _secret(name)
        if not s:
            continue
        try:
            return _run(s, origin, dest, date)
        except Expired as e:
            last = e
    s = _mint(origin, dest)  # raises BLOCKED / a clear error when it cannot
    return _run(s, origin, dest, date)


def _run(s, origin, dest, date):
    p = dict(s["trip_params"])
    if s.get("pair") == [origin.lower(), dest.lower()]:
        ids = {"from_place_id": p["from_place_id"], "to_place_id": p["to_place_id"]}  # minted for exactly this pair: no place search needed
    else:
        ids = {"from_place_id": _place(s, origin), "to_place_id": _place(s, dest)}
    p.update(ids)
    p["departure_date"] = date
    base = {"fn": origin, "tn": dest, "db": date}
    rows = _pages(s, p, date, "https://www.blablacar.fr/search?" + U.urlencode({**base, "transport_type": "BUS"}), False)
    try:  # carpools are a bonus: if they fail, the buses are still returned
        rows += _pages(s, p, date, "https://www.blablacar.fr/search?" + U.urlencode(base), True)
    except Exception:
        pass
    return rows, ""


def parse(j, date, link, carpool=False):
    rows = []
    d0 = datetime.date.fromisoformat(date)
    for it in j.get("results_content", {}).get("results", {}).get("search_items", []):
        t = it.get("trip")
        if not t:
            continue
        try:
            iti = t["travel_details"]["itinerary"]
            pr = json.dumps(t.get("action", {}))
            m = re.search(r'"price":\s*"(\d+(?:[.,]\d+)?)', pr)
            if not m:
                continue
            dur = re.search(r"(\d+)h(\d\d)?", iti["total_duration"]["label"])
            mins = int(dur.group(1)) * 60 + int(dur.group(2) or 0)
            dep = f"{date}T{iti['departure']['time']}"
            delta = int(re.sub(r"\D", "", iti.get("day_delta", {}).get("label", "") or "0") or 0)
            arr = f"{(d0 + datetime.timedelta(days=delta)).isoformat()}T{iti['arrival']['time']}"
            if carpool:  # the car leaves and arrives at its own places, often not the station: say so
                car = f"Carpool {iti['departure'].get('primary_location', '')} → {iti['arrival'].get('primary_location', '')}".strip()
            else:
                car = (t["travel_details"].get("provider", {}).get("profiles") or [{}])[0].get("carrier", {}).get("name", "BlaBlaCar Bus")
            rows.append({"source": "BlaBlaCar", "mode": "carpool" if carpool else "bus", "depart": dep, "arrive": arr, "minutes": mins, "price": float(m.group(1).replace(",", ".")),
                         "changes": 1 if iti.get("has_connection") else 0, "label": car, "link": link,
                         "from": iti["departure"].get("primary_location", ""), "to": iti["arrival"].get("primary_location", "")})
        except Exception:
            continue
    return rows
