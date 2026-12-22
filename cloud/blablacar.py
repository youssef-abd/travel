"""BlaBlaCar from a cloud runner: its pages always show a captcha to datacenter IPs, so this replays an anonymous browser session that the owner captured on
his PC (app/bbc_session.py, stored in the hosted page's private store). No check is solved here. When the session has expired the adapter says so."""
import datetime, json, os, re, urllib.parse as U, urllib.request
from curl_cffi import requests as C


def _secret():
    req = urllib.request.Request(os.environ["HOSTED_URL"].rstrip("/") + "/api/secret?name=bbc", headers={"x-runner": os.environ["RUNNER_SECRET"], "user-agent": "travel-runner"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=30))
    except Exception:
        raise LookupError("BlaBlaCar: no saved session yet. Run bbc_session.cmd once on your PC")


def _place(s, text):
    sg = s.get("suggest")
    if not sg:
        raise LookupError("BlaBlaCar: the saved session has no place-search call. Run bbc_session.cmd again")
    url = sg["url"].replace("{q}", U.quote(text))
    r = C.get(url, headers=s["headers"], cookies=s["cookies"], impersonate="chrome", timeout=30)
    if r.status_code in (401, 403):
        raise LookupError("BlaBlaCar session expired. Run bbc_session.cmd on your PC")
    for tok in re.findall(r"eyJ[A-Za-z0-9_\-+/=%]{20,}", r.text):  # place ids are base64 json {"i": "<google id>", ...}
        return U.unquote(tok)
    raise LookupError(f"BlaBlaCar: no place found for '{text}'")


MAXPAGES = 5


def search(origin, dest, date):
    s = _secret()
    p = dict(s["trip_params"])
    p.update({"from_place_id": _place(s, origin), "to_place_id": _place(s, dest), "departure_date": date})
    link = "https://www.blablacar.fr/search?" + U.urlencode({"fn": origin, "tn": dest, "db": date, "transport_type": "BUS"})
    rows, cur = [], None
    for _ in range(MAXPAGES):  # a page holds about 10 trips; the answer names the next one in pagination.next_cursor
        q = dict(p)
        if cur:
            q["from_cursor"] = cur
        r = C.get(s["trip_url"], params=q, headers=s["headers"], cookies=s["cookies"], impersonate="chrome", timeout=40)
        if r.status_code in (401, 403) or "captcha" in r.text[:400].lower():
            if rows:
                break  # keep what the earlier pages gave
            raise LookupError("BlaBlaCar session expired. Run bbc_session.cmd on your PC")
        r.raise_for_status()
        j = r.json()
        page = parse(j, date, link)
        rows += page
        nxt = ((j.get("results_content") or {}).get("results") or {}).get("pagination", {}).get("next_cursor")
        if not page or not nxt or nxt == cur:
            break
        cur = nxt
    return rows, ""


def parse(j, date, link):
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
            car = (t["travel_details"].get("provider", {}).get("profiles") or [{}])[0].get("carrier", {}).get("name", "BlaBlaCar Bus")
            rows.append({"source": "BlaBlaCar", "mode": "bus", "depart": dep, "arrive": arr, "minutes": mins, "price": float(m.group(1).replace(",", ".")),
                         "changes": 1 if iti.get("has_connection") else 0, "label": car, "link": link})
        except Exception:
            continue
    return rows
