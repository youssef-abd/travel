"""Builds app/routes.json: the REAL path of every route on the Travel map, so the map draws roads and flight arcs instead of a straight line.

    python scripts/build_routes.py [origin_key ...]        (default: lyon)

- road: driving geometry from the public OSRM demo server (OpenStreetMap data), used for buses. One request per destination, 1.5 s apart, run rarely
  (only coordinates of two cities are sent, nothing personal). A city OSRM cannot reach by road (islands, Channel) gets no road line.
- arc: great-circle path (what an aircraft really flies), computed here, no service.
- rail: NOT here yet (no free rail-routing service found; see HANDOFF.md section 7).
Output is projected into the same x,y space as app/map.json and simplified (Douglas-Peucker). Re-run after adding a city or an origin.
"""
import json, math, sys, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_eumap import COORDS, proj, dp, W, H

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


def main():
    origins = sys.argv[1:] or ["lyon"]
    out = json.load(open(OUT, encoding="utf-8")) if OUT.exists() else {}
    for o in origins:
        res = out.setdefault(o, {})
        for k, c in COORDS.items():
            if k == o or k in res:
                continue
            x, y = proj(c[1], c[0])
            if not (0 <= x <= W and 0 <= y <= H):
                continue
            e = {"arc": path(arc(COORDS[o], c), .6)}
            try:
                g, km = road(COORDS[o], c)
                if g:
                    e["road"] = path(g, .7); e["km"] = round(km)
            except Exception as ex:
                print("road failed", o, k, ex)
            time.sleep(1.5)
            res[k] = e
            print(o, "->", k, "road" if "road" in e else "no road", e.get("km", ""))
            json.dump(out, open(OUT, "w", encoding="utf-8"), separators=(",", ":"))
    print("KB", round(OUT.stat().st_size / 1024))


if __name__ == "__main__":
    main()
