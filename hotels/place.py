"""One place lookup shared by every source, so no source knows a fixed city. Only the city NAME is sent out (OpenStreetMap Nominatim, Wikidata); both are open and free.
resolve(name) -> {name, name_en, country, lat, lon, south, north, west, east, wikidata}   tripadvisor_geo(name) -> 'g187265' or None.
Answers are cached in hotels/.cache/places.json (delete the file to refresh)."""
import json, math, os, unicodedata

_CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".cache", "places.json")
_UA = {"User-Agent": "personal-trip-planner/1.0", "accept-language": "en"}


def _load():
    try:
        return json.load(open(_CACHE, encoding="utf-8"))
    except Exception:
        return {}


def _save(c):
    os.makedirs(os.path.dirname(_CACHE), exist_ok=True)
    json.dump(c, open(_CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def key(city):
    return " ".join(city.strip().lower().split())


def ascii_name(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def resolve(city):
    """City name (any language) -> its English name, country, centre and bounding box. Raises if OpenStreetMap does not know it."""
    c = _load(); k = "place:" + key(city)
    if k in c:
        return c[k]
    from curl_cffi import requests as C
    r = C.get("https://nominatim.openstreetmap.org/search", params={"q": city, "format": "jsonv2", "limit": 1, "addressdetails": 1, "extratags": 1, "featuretype": "city"},
              headers=_UA, impersonate="chrome", timeout=30).json()
    if not r:
        r = C.get("https://nominatim.openstreetmap.org/search", params={"q": city, "format": "jsonv2", "limit": 1, "addressdetails": 1, "extratags": 1},
                  headers=_UA, impersonate="chrome", timeout=30).json()
    if not r:
        raise RuntimeError(f"place: '{city}' not found on OpenStreetMap")
    x = r[0]; s, n, w, e = (float(v) for v in x["boundingbox"])
    out = {"name": city.strip(), "name_en": x.get("name") or city.strip(), "country": (x.get("address") or {}).get("country"),
           "lat": float(x["lat"]), "lon": float(x["lon"]), "south": s, "north": n, "west": w, "east": e, "wikidata": (x.get("extratags") or {}).get("wikidata")}
    c[k] = out; _save(c)
    return out


def tripadvisor_geo(city):
    """Tripadvisor geo id ('g187265') from Wikidata (property P3134 of the city's entry), or None when Wikidata has none."""
    from curl_cffi import requests as C
    p = resolve(city); c = _load(); k = "ta:" + key(city)
    if k in c:
        return c[k]
    q = p.get("wikidata"); geo = None
    if q:
        claims = C.get(f"https://www.wikidata.org/wiki/Special:EntityData/{q}.json", impersonate="chrome", timeout=30).json()["entities"][q]["claims"]
        ids = [x["mainsnak"]["datavalue"]["value"] for x in claims.get("P3134", []) if x["mainsnak"].get("datavalue")]
        ids = [i for i in ids if str(i).isdigit()]
        geo = "g" + ids[0] if ids else None
    if not geo:  # last resort, one web search for the city's Tripadvisor hotels page; accepted only when the page name matches the city
        try:
            r = C.post("https://html.duckduckgo.com/html/", data={"q": f"tripadvisor hotels {p['name_en']} {p.get('country') or ''}"}, impersonate="chrome", timeout=30)
            import re
            want = re.sub(r"[^a-z]", "", ascii_name(p["name_en"]).lower())
            for g, slug in re.findall(r"Hotels-(g\d+)-([A-Za-z_]+?)-Hotels", r.text):
                if re.sub(r"[^a-z]", "", slug.split("_")[0].lower()) == want:
                    geo = g; break
        except Exception:
            pass
    if geo:
        c[k] = geo; _save(c)
    return geo


def hostelworld_city_id(city):
    """Hostelworld city id: the city page's own map link carries it (...&type=city&id=1180). Tries the name as given, then its English name."""
    import re
    from curl_cffi import requests as C
    c = _load(); k = "hw:" + key(city)
    if k in c:
        return c[k]
    names = [city.strip()]
    try:
        names.append(resolve(city)["name_en"])
    except Exception:
        pass
    for n in dict.fromkeys(names):
        r = C.get("https://www.hostelworld.com/hostels/" + n.replace(" ", "-"), impersonate="chrome", timeout=40, headers={"accept-language": "en"})
        m = re.search(r"city=[^&]+&amp;type=city&amp;id=(\d+)", r.text) if r.status_code == 200 else None
        if m:
            c[k] = int(m.group(1)); _save(c)
            return c[k]
    return None
