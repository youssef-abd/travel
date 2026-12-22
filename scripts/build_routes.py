"""Builds app/routes.json: the REAL path of every route on the Travel map, so the map draws roads and flight arcs instead of a straight line.

    python scripts/build_routes.py [origin_key ...]        (default: lyon)

- road: driving geometry from the public OSRM demo server (OpenStreetMap data), used for buses. One request per destination, 1.5 s apart, run rarely
  (only coordinates of two cities are sent, nothing personal). A city OSRM cannot reach by road (islands, Channel) gets no road line.
- arc: great-circle path (what an aircraft really flies), computed here, no service.
- rail: real train path from Transitous (public MOTIS journey planner, GTFS timetables of European railways, api.transitous.org). One request per
  destination for a weekday morning journey (RAIL modes, walking legs dropped); also stores the scheduled duration (rmins) and number of changes (rchg).
  Paths come from timetable shapes, so a few operators may only give stop-to-stop lines. No train found = no rail key.
Output is projected into the same x,y space as app/map.json and simplified (Douglas-Peucker). Re-run after adding a city or an origin.
"""
import json, math, sys, time, urllib.parse, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_eumap import COORDS, NAMES, proj, dp, W, H

OUT = Path(__file__).resolve().parent.parent / "app" / "routes.json"
UA = "travel-personal-map/1.0 (one-off precompute)"


def path(pts, eps):
    pts = dp([proj(lon, lat) for lon, lat in pts], eps)
    return "M" + "L".join(f"{x:g} {y:g}" for x, y in pts)


def arc(a, b, n=48):  # a, b = (lat, lon); great circle
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    d = 2 * math.asin(math.sqrt(math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2))
    out = []
    for i in range(n + 1):
        f = i / n
        A, B = math.sin((1 - f) * d) / math.sin(d), math.sin(f * d) / math.sin(d)
        x = A * math.cos(la1) * math.cos(lo1) + B * math.cos(la2) * math.cos(lo2)
        y = A * math.cos(la1) * math.sin(lo1) + B * math.cos(la2) * math.sin(lo2)
        z = A * math.sin(la1) + B * math.sin(la2)
        out.append((math.degrees(math.atan2(y, x)), math.degrees(math.atan2(z, math.hypot(x, y)))))
    return out


def road(a, b):
    u = f"https://router.project-osrm.org/route/v1/driving/{a[1]},{a[0]};{b[1]},{b[0]}?overview=full&geometries=geojson"
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60) as r:
        j = json.load(r)
    if j.get("code") != "Ok":
        return None, None
    rt = j["routes"][0]
    return rt["geometry"]["coordinates"], rt["distance"] / 1000


RAIL_DATE = "2027-01-12T07:00:00Z"  # a Tuesday: a normal working-day timetable


def decode(pts, prec=6):  # Google polyline, precision 6 -> [(lon, lat)]
    out, i, lat, lon, f = [], 0, 0, 0, 10 ** prec
    while i < len(pts):
        for k in (0, 1):
            sh = res = 0
            while True:
                b = ord(pts[i]) - 63; i += 1; res |= (b & 31) << sh; sh += 5
                if b < 32: break
            d = ~(res >> 1) if res & 1 else res >> 1
            if k == 0: lat += d
            else: lon += d
        out.append((lon / f, lat / f))
    return out


STATIONS = Path(__file__).resolve().parent / "stations.json"  # city key -> [lat, lon, name] of its main rail stop (public timetable data, committed)


def station(k, c, cache):
    """Main rail stop of a city: Transitous geocoder, stops within 12 km of the city centre, the most important one."""
    if k in cache:
        return cache[k]
    name = NAMES.get(k, k.title())
    u = "https://api.transitous.org/api/v1/geocode?type=STOP&text=" + urllib.parse.quote(name)
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60) as r:
        res = json.load(r)
    near = [x for x in res if abs(x["lat"] - c[0]) < .11 and abs(x["lon"] - c[1]) < .16]
    cache[k] = [near[0]["lat"], near[0]["lon"], near[0]["name"]] if near else None
    if near:  # the geocoder ranks by relevance; among stops near the centre keep the highest importance
        b = max(near, key=lambda x: x.get("importance", 0)); cache[k] = [b["lat"], b["lon"], b["name"]]
    time.sleep(1)
    return cache[k]


def rail(a, b):  # a, b = (lat, lon) of two stations
    u = (f"https://api.transitous.org/api/v5/plan?fromPlace={a[0]},{a[1]}&toPlace={b[0]},{b[1]}&time={RAIL_DATE}&transitModes=RAIL"
         "&numItineraries=6&detailedLegs=true&maxTransfers=4")
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=90) as r:
        j = json.load(r)
    best = None
    for it in j.get("itineraries") or []:
        legs = [l for l in it["legs"] if l["mode"] != "WALK" and l.get("legGeometry")]
        if not legs or it["duration"] > 14 * 3600:
            continue
        key = (it["duration"], len(legs))
        if best is None or key < best[0]:
            best = (key, legs, it)
    if not best:
        return None
    pts = []
    for l in best[1]:
        pts += decode(l["legGeometry"]["points"], l["legGeometry"].get("precision", 6))
    return pts, round(best[2]["duration"] / 60), len(best[1]) - 1


def main():
    origins = sys.argv[1:] or ["lyon"]
    st = json.load(open(STATIONS, encoding="utf-8")) if STATIONS.exists() else {}
    out = json.load(open(OUT, encoding="utf-8")) if OUT.exists() else {}
    for o in origins:
        res = out.setdefault(o, {})
        for k, c in COORDS.items():
            if k == o:
                continue
            x, y = proj(c[1], c[0])
            if not (0 <= x <= W and 0 <= y <= H):
                continue
            e = res.setdefault(k, {})
            if "arc" not in e:
                e["arc"] = path(arc(COORDS[o], c), .6)
            if "road" not in e and not e.get("noroad"):
                try:
                    g, km = road(COORDS[o], c)
                    if g: e["road"] = path(g, .7); e["km"] = round(km)
                    else: e["noroad"] = 1
                except Exception as ex:
                    print("road failed", o, k, ex)
                time.sleep(1.5)
            if "rail" not in e and not e.get("norail"):
                try:
                    sa, sb = station(o, COORDS[o], st), station(k, c, st)
                    json.dump(st, open(STATIONS, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
                    r = rail(sa[:2], sb[:2]) if sa and sb else None
                    if r: e["rail"] = path(r[0], .7); e["rmins"] = r[1]; e["rchg"] = r[2]
                    else: e["norail"] = 1
                except Exception as ex:
                    print("rail failed", o, k, ex)
                time.sleep(1.5)
            print(o, "->", k, "road" if "road" in e else "-", "rail %sm %s chg" % (e["rmins"], e["rchg"]) if "rail" in e else "no rail")
            json.dump(out, open(OUT, "w", encoding="utf-8"), separators=(",", ":"))
    print("KB", round(OUT.stat().st_size / 1024))


if __name__ == "__main__":
    main()
