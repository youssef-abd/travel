"""Builds app/map.json for the Travel page's Europe map: country outlines (simplified) + x,y of every city the scouts know.

    python scripts/build_eumap.py <countries.geojson>
Outlines: https://raw.githubusercontent.com/datasets/geo-countries/master/data/countries.geojson (14 MB, download to .tmp/geo/, delete after).
Same method as ai-job-search/scripts/build_map.py (the stage desk / Joreva map): equirectangular projection squeezed by cos(mid latitude),
Douglas-Peucker simplification, one SVG path string per group. Cities are a fixed table (no geocoding service, nothing is sent anywhere).
The key function CITY_KEY exists twice: here and in app/index.html (cityKey). Keep them identical.
To add a city the scouts should know: add it to COORDS (+ ALIAS for other spellings, NAMES for the label), then rerun this script.
"""
import json, math, re, sys, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "app" / "map.json"
LON0, LON1, LAT0, LAT1 = -10.5, 29.0, 31.0, 58.0
W = 1000
K = math.cos(math.radians((LAT0 + LAT1) / 2))
H = round(W * (LAT1 - LAT0) / ((LON1 - LON0) * K))

# lat, lon of every city used by cloud/scout.py CANDIDATES and cloud/fscout.py DESTS, plus origins
COORDS = {
    "paris": (48.857, 2.352), "marseille": (43.296, 5.37), "nice": (43.71, 7.262), "toulouse": (43.605, 1.444), "bordeaux": (44.838, -0.579),
    "montpellier": (43.611, 3.877), "grenoble": (45.188, 5.725), "annecy": (45.899, 6.129), "avignon": (43.949, 4.806), "nimes": (43.837, 4.36),
    "clermont ferrand": (45.777, 3.087), "dijon": (47.322, 5.041), "strasbourg": (48.573, 7.752), "lille": (50.629, 3.057), "nantes": (47.218, -1.554),
    "rennes": (48.117, -1.678), "perpignan": (42.699, 2.895), "lyon": (45.764, 4.835), "saint etienne": (45.439, 4.387), "chambery": (45.564, 5.918),
    "geneva": (46.204, 6.143), "lausanne": (46.52, 6.633), "zurich": (47.377, 8.54), "basel": (47.56, 7.59), "bern": (46.948, 7.447), "lugano": (46.004, 8.951),
    "milan": (45.464, 9.19), "turin": (45.07, 7.687), "genoa": (44.405, 8.946), "florence": (43.769, 11.255), "rome": (41.903, 12.496), "venice": (45.44, 12.316),
    "naples": (40.852, 14.268), "barcelona": (41.385, 2.173), "madrid": (40.417, -3.704), "valencia": (39.47, -0.376), "palma": (39.57, 2.65),
    "malaga": (36.72, -4.42), "seville": (37.389, -5.984), "lisbon": (38.722, -9.139), "porto": (41.158, -8.629), "brussels": (50.85, 4.352),
    "amsterdam": (52.368, 4.904), "london": (51.507, -0.128), "dublin": (53.35, -6.26), "edinburgh": (55.953, -3.188), "cologne": (50.938, 6.96),
    "frankfurt": (50.11, 8.682), "munich": (48.135, 11.582), "berlin": (52.52, 13.405), "stuttgart": (48.776, 9.183), "nuremberg": (49.452, 11.077),
    "luxembourg": (49.612, 6.13), "prague": (50.075, 14.438), "vienna": (48.208, 16.373), "budapest": (47.498, 19.04), "krakow": (50.065, 19.945),
    "copenhagen": (55.676, 12.568), "athens": (37.984, 23.728), "marrakech": (31.63, -8.008), "andorra": (42.507, 1.522), "monaco": (43.738, 7.424),
}
ALIAS = {  # other spellings (French / German) -> key in COORDS
    "geneve": "geneva", "genf": "geneva", "bale": "basel", "berne": "bern", "genes": "genoa", "venise": "venice", "venezia": "venice", "barcelone": "barcelona",
    "valence espagne": "valencia", "valence": "valencia", "lisbonne": "lisbon", "bruxelles": "brussels", "londres": "london", "francfort": "frankfurt",
    "vienne": "vienna", "wien": "vienna", "andorre": "andorra", "naples": "naples", "napoli": "naples", "milano": "milan", "torino": "turin", "roma": "rome",
    "koln": "cologne", "munchen": "munich", "praha": "prague", "cracovie": "krakow", "athenes": "athens", "copenhague": "copenhagen", "seville": "seville",
    "edimbourg": "edinburgh", "dublin": "dublin", "nuremberg": "nuremberg", "nurnberg": "nuremberg", "saint etienne": "saint etienne", "st etienne": "saint etienne",
}
NAMES = {"clermont ferrand": "Clermont-Ferrand", "saint etienne": "Saint-Étienne", "nimes": "Nîmes", "zurich": "Zürich", "geneva": "Geneva", "krakow": "Kraków",
         "malaga": "Málaga", "chambery": "Chambéry", "andorra": "Andorra"}
KEEP_FR = {"FRA"}


def city_key(name):
    t = unicodedata.normalize("NFD", (name or "").split(",")[0].replace("’", " ")).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\(.*?\)", " ", t)
    t = re.sub(r"\bst\b\.?-?", "saint ", t)
    t = re.sub(r"[^a-z]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def proj(lon, lat):
    return [round((lon - LON0) / (LON1 - LON0) * W, 1), round((LAT1 - lat) / (LAT1 - LAT0) * H, 1)]


def proj_ring(ring):
    return [[round((x - LON0) / (LON1 - LON0) * W, 1), round((LAT1 - y) / (LAT1 - LAT0) * H, 1)] for x, y in ring]


def dp(pts, eps):
    if len(pts) < 3:
        return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    dx, dy = x2 - x1, y2 - y1
    n = math.hypot(dx, dy) or 1e-9
    i, dmax = 0, 0
    for k in range(1, len(pts) - 1):
        d = abs(dy * pts[k][0] - dx * pts[k][1] + x2 * y1 - y2 * x1) / n
        if d > dmax:
            i, dmax = k, d
    if dmax > eps:
        return dp(pts[: i + 1], eps)[:-1] + dp(pts[i:], eps)
    return [pts[0], pts[-1]]


def outline(geoms):
    out = []
    for g in geoms:
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for poly in polys:
            ring = poly[0]
            if not any(LON0 - 1 < x < LON1 + 1 and LAT0 - 1 < y < LAT1 + 1 for x, y in ring):
                continue
            pts = proj_ring(ring)
            mid = len(pts) // 2
            pts = dp(pts[: mid + 1], 0.7)[:-1] + dp(pts[mid:], 0.7)
            area = abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))) / 2
            if len(pts) >= 4 and area > 6:  # drop specks (tiny islands)
                out.append("M" + "L".join(f"{x} {y}" for x, y in pts) + "Z")
    return "".join(out)


def main():
    geo = json.load(open(sys.argv[1], encoding="utf-8"))
    groups = {"fr": [], "o": []}
    for f in geo["features"]:
        iso = f["properties"].get("ISO3166-1-Alpha-3") or f["properties"].get("ISO_A3") or ""
        groups["fr" if iso in KEEP_FR else "o"].append(f["geometry"])
    paths = {k: outline(v) for k, v in groups.items()}
    cities = {}
    for k, (lat, lon) in COORDS.items():
        x, y = proj(lon, lat)
        if 0 <= x <= W and 0 <= y <= H:
            cities[k] = {"x": x, "y": y, "name": NAMES.get(k, k.title())}
    json.dump({"w": W, "h": H, "paths": paths, "cities": cities, "alias": ALIAS}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("cities:", len(cities), "| size KB:", round(OUT.stat().st_size / 1024), "| canvas", W, H)


if __name__ == "__main__":
    main()
