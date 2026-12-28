"""Merge the same hotel found by several sources into ONE row with every offer side by side.
    python merge.py <search.json> [merged.json]        (search.json = output of `python search.py <city> <in> <out> out.json [--browser]`)
    from merge import merge; hotels = merge(results, city="Lyon")

Matching (no ground truth exists, so it is deliberately strict: a wrong merge hides a price, a missed merge only duplicates a row):
  * names are reduced to distinguishing words (accents, 'hotel', the city name, 'by', articles... removed);
  * two rows are the same hotel when their names agree AND nothing contradicts it: coordinates (when both rows have them) within 150 m (or 400 m for a near-exact name),
    stars differing by at most 1 when both known, same numbers in the name, same brand variant (ibis vs ibis Styles vs ibis budget);
  * one hotel never contains two rows of the same source;
  * Airbnb listings and other host-titled stays (kind apartment/room/villa/homestay) are never merged: their names are listing titles, not hotel names.
Prices stay what each source says: Booking/Trip.com show the room they feature, Google/Xotelo the cheapest, Hostelworld a dorm bed per person: every offer keeps its `source` and `note`,
and an offer far below the others is flagged `suspicious_low` instead of silently winning."""
import json, math, re, sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher

import place

STOP = {"hotel", "hotels", "hostel", "the", "by", "le", "la", "les", "de", "du", "des", "d", "l", "et", "and", "a", "au", "aux", "en", "in", "at", "of", "sur", "von", "der", "die", "das",
        "hôtel", "appart", "apparthotel", "aparthotel", "residence", "résidence"}
VARIANT = {"styles", "budget", "premium", "suites", "suite", "express", "comfort", "quality", "essential", "junior", "plus", "classe", "classic", "lodge", "resort", "spa", "inn", "city", "premiere", "first"}
NO_MERGE = {"airbnb"}
NO_MERGE_KINDS = {"apartment", "room", "holhome", "villa", "homestay", "other"}  # listings with a host-written title, not a hotel name
NOTE = {"booking": "room featured on the page", "tripcom": "room featured on the page", "hostelworld": "dorm bed per person (private room in `private_night`)",
        "google_hotels": "cheapest offer", "xotelo": "cheapest seller, price per night x nights", "kayak": "cheapest seller", "agoda": "cheapest listed", "lastminute": "as listed",
        "hrs": "as listed", "hotels": "as listed", "expedia": "as listed", "trivago": "best seller shown by Trivago", "accor": "public rate (member rate in `member_price_total`)", "abritel": "as listed"}


def src_id(row):
    return re.sub(r"[^a-z]", "", place.ascii_name(row.get("source") or "").lower().replace(".com", ""))


TRANSLATE = {"st": "saint", "ste": "sainte", "south": "sud", "north": "nord", "east": "est", "west": "ouest", "center": "centre", "central": "centre", "station": "gare", "aparthotel": "appart", "apparthotel": "appart"}
CHAINS = {"ibis", "novotel", "mercure", "campanile", "kyriad", "formule", "premiere", "sofitel", "pullman", "holiday", "hilton", "marriott", "radisson", "citadines", "odalys", "lagrange", "adagio",
          "residhome", "residhotel", "hyatt", "best", "western", "mama", "balladins", "comfort", "quality", "sejours", "affaires", "appart", "intercontinental", "courtyard", "hampton", "moxy", "ac", "nh",
          "centre", "gare", "grand", "royal", "palace", "plaza", "boutique", "central", "confluence", "perrache", "villeurbanne", "vieux", "presquile"}


def tokens(name, city_words):
    name = re.sub(r"\([^)]*\)", " ", name or "")  # '(Hotel Victoria Lyon ...)' repeats the name in another spelling
    s = place.ascii_name(name).lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return [TRANSLATE.get(t, t) for t in s.split() if t not in STOP and t not in city_words and len(t) > 0]


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def dist_m(a, b):
    la, oa, lb, ob = num(a.get("lat")), num(a.get("lng")), num(b.get("lat")), num(b.get("lng"))
    if None in (la, oa, lb, ob):
        return None
    dlat, dlon = math.radians(lb - la), math.radians(ob - oa)
    h = math.sin(dlat / 2) ** 2 + math.cos(math.radians(la)) * math.cos(math.radians(lb)) * math.sin(dlon / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def _match(ta, tb, generic=frozenset()):
    """Soft Jaccard on the distinguishing words: a word matches an equal word or a spelling variant (ratio >= 0.85). Returns (score, core) where core = how many matched
    words are NOT `generic` (a word that names several different hotels of ONE source in this batch is a district, street or brand, not an identifier)."""
    sa, sb = set(ta), set(tb)
    if not sa or not sb:
        return 0.0, 0
    if {t for t in sa if t.isdigit()} != {t for t in sb if t.isdigit()}:
        return 0.0, 0
    if (sa & VARIANT) != (sb & VARIANT) and ((sa | sb) & CHAINS):
        return 0.0, 0  # 'ibis' vs 'ibis Styles' are two products; for an independent hotel a trailing Spa / Inn / Resort / Suites is only decoration ('Jupiter Lisboa Hotel - Rooftop & Spa')
    small, big = (sa, sb) if len(sa) <= len(sb) else (sb, sa)
    left, matched, core = set(big), 0, 0
    for t in small:
        if t in left:
            left.discard(t); matched += 1; core += t not in generic; continue
        best = max(((SequenceMatcher(None, t, u).ratio(), u) for u in left if not u.isdigit() and not t.isdigit()), default=(0, None))
        if best[0] >= 0.85:
            left.discard(best[1]); matched += 1; core += t not in generic and best[1] not in generic
    jac = matched / (len(sa) + len(sb) - matched)
    contain = matched / len(small) if len(small) >= 2 and core >= 1 else 0.0
    # 'Hotel Berlioz' inside 'Hotel Villa Berlioz': one distinctive word that is not a chain, a district or a street
    single = 0.86 if len(small) == 1 and matched == 1 and len(next(iter(small))) >= 6 and next(iter(small)) not in CHAINS and next(iter(small)) not in generic and len(big) <= 3 else 0.0
    return max(jac, 0.9 * contain, single), core


def name_score(ta, tb):
    return _match(ta, tb)[0]


def same_hotel(a, b, generic=frozenset()):
    """a, b = dict(row=..., toks=...). `generic` = words that name several hotels of one source in this batch (see _match)."""
    ra, rb = a["row"], b["row"]
    sc, core = _match(a["toks"], b["toks"], generic)
    if sc == 0:
        return False
    sa, sb = ra.get("stars"), rb.get("stars")
    d = dist_m(ra, rb)
    if sa and sb and abs(sa - sb) > 1 and not (d is not None and d <= 60 and sc >= 0.9 and category_of(ra) == category_of(rb)):
        return False  # stars differ by 2+: not the same hotel, unless the same spot and a near-identical name say a source has the wrong star value (Agoda 1 for a 4-star)
    if category_of(ra) != category_of(rb):
        return d is not None and d <= 150 and sc >= 0.9  # a hostel and a hotel: only a known position within 150 m and a near-identical name (a lone shared word scores 0.86) make them one place
    sa_, sb_ = set(a["toks"]), set(b["toks"])
    small_, big_ = (sa_, sb_) if len(sa_) <= len(sb_) else (sb_, sa_)
    if d is not None and d <= 60 and len(small_) >= 2 and small_ <= big_ and not any(t.isdigit() for t in big_ - small_):
        return True  # same spot and one name is entirely inside the other, even when its words are brand-wide ('Altis Avenida' in 'Altis Avenida member of Preferred Hotels & Resorts')
    if d is not None and d <= 60 and sc >= 0.5:
        return True  # the same spot (within 60 m) and a clearly related name: coordinates are better evidence than words
    if core == 0 and sc < 0.85:
        return False  # the names only share district/brand words and are not near-equal: 'Hotel Bastille' is not 'Bastille De Launay'
    if d is not None:
        return (d <= 150 and sc >= 0.5) or (d <= 400 and sc >= 0.8)
    return sc >= 0.85


IMAGE_ORDER = ["Booking.com", "Agoda", "Hostelworld", "Trip.com", "Xotelo", "HRS", "Accor", "Trivago", "Google Hotels", "Expedia", "Airbnb"]  # whose photo a merged place shows when several have one


def pick_image(rows):
    have = [r for r in rows if r.get("image")]
    return min(have, key=lambda r: IMAGE_ORDER.index(r["source"]) if r["source"] in IMAGE_ORDER else 99)["image"] if have else None


def pick_images(rows, n=6):
    """photos of one place from every source that has some: first photos of each source first (so the set is varied), then the second ones, and so on"""
    lists = []
    for r in sorted(rows, key=lambda r: IMAGE_ORDER.index(r["source"]) if r["source"] in IMAGE_ORDER else 99):
        got = [u for u in (r.get("images") or ([r["image"]] if r.get("image") else [])) if u]
        if got:
            lists.append(got)
    out = []
    for k in range(max((len(g) for g in lists), default=0)):
        for g in lists:
            if k < len(g) and g[k] not in out:
                out.append(g[k])
    return out[:n]


def merge(results, city=""):
    """results = list of {source, rows|error} as returned by search.search(). Returns hotels (merged), sorted by best total price."""
    cw = set(tokens(city, set())) | set(tokens(place.resolve(city)["name_en"], set())) if city else set()
    items = []
    for res in results:
        for r in res.get("rows", []):
            items.append({"row": r, "toks": tokens(r["name"], cw), "src": src_id(r)})
    # candidate pairs through a shared token (inverted index) so 2,000 rows do not mean 2 million comparisons
    idx = defaultdict(list)
    for i, it in enumerate(items):
        if it["src"] in NO_MERGE or (it["row"].get("kind") or "").lower() in NO_MERGE_KINDS:
            continue
        for t in set(it["toks"]):
            idx[t].append(i)
    pairs = set()
    for ids in idx.values():
        if len(ids) > 400:  # a token like 'ibis' in 100 hotels: pairs still come from the rarer tokens
            continue
        for x in range(len(ids)):
            for y in range(x + 1, len(ids)):
                pairs.add((ids[x], ids[y]))
    per_src = defaultdict(lambda: defaultdict(list))  # word -> source -> rows of that source containing it
    for k, it in enumerate(items):
        if it["src"] in NO_MERGE or (it["row"].get("kind") or "").lower() in NO_MERGE_KINDS:
            continue
        for t in set(it["toks"]):
            per_src[t][it["src"]].append(k)

    def elsewhere(ks):  # two rows of one source that are NOT the same place: unknown position or > 100 m apart (the same building listed twice does not make a word generic)
        a = items[ks[0]]["row"]
        return any((d := dist_m(a, items[k]["row"])) is None or d > 100 for k in ks[1:])

    generic = frozenset(t for t, bysrc in per_src.items() if any(len(v) >= 2 and elsewhere(v) for v in bysrc.values()))
    scored = []
    for i, j in pairs:
        a, b = items[i], items[j]
        if a["src"] == b["src"]:
            continue
        if same_hotel(a, b, generic):
            d = dist_m(a["row"], b["row"])
            scored.append((-name_score(a["toks"], b["toks"]), d if d is not None else 9e9, i, j))
    scored.sort()
    parent, members = list(range(len(items))), {i: {i} for i in range(len(items))}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x

    for _, _, i, j in scored:
        ci, cj = find(i), find(j)
        if ci == cj:
            continue
        si, sj = {items[k]["src"] for k in members[ci]}, {items[k]["src"] for k in members[cj]}
        if si & sj:
            continue  # two rows of one source would be two different hotels
        # every pair across the two groups with known coordinates must also be close (stops chains A-B-C where A and C are 2 km apart)
        if any((d := dist_m(items[a]["row"], items[b]["row"])) is not None and d > 500 for a in members[ci] for b in members[cj]):
            continue
        parent[cj] = ci; members[ci] |= members.pop(cj)
    out = []
    for ids in members.values():
        out.append(_build([items[k]["row"] for k in sorted(ids)]))
    out.sort(key=lambda h: (h["best"]["price_total"] if h["best"] else 9e9))
    return out


HOSTEL_KINDS = {"hostel", "auberge"}
APARTMENT_KINDS = NO_MERGE_KINDS | {"appartement", "appartment", "appartments", "maison", "studio", "rental", "chambre", "loft", "chalet", "gite", "bateau", "cabane", "peniche"}


def _kind_key(kind):
    return re.sub(r"[^a-z]", "", place.ascii_name(kind or "").lower())


def category_of(row):
    """The obvious marker for a list that mixes everything: 'hotel' | 'hostel' | 'apartment' (Airbnb-type: a whole flat, a room, a house with a host-written title)."""
    k = _kind_key(row.get("kind"))
    if src_id(row) == "airbnb" or k in APARTMENT_KINDS:
        return "apartment"
    if k in HOSTEL_KINDS:
        return "hostel"
    return "hotel"  # incl. apart-hotels, B&Bs, guest houses: operated lodging with a hotel-style listing


def _hash_id(category, name, lat, lng):
    import hashlib
    return hashlib.sha1(f"{category}|{' '.join(sorted(set(tokens(name, set()))))}|{round(lat, 3) if lat is not None else ''}|{round(lng, 3) if lng is not None else ''}".encode()).hexdigest()[:10]



def _offers(rows):
    offers = []
    for r in rows:
        src = src_id(r)
        o = {"source": r["source"], "price_total": r.get("price_total"), "price_night": r.get("price_night"), "link": r.get("link"), "note": NOTE.get(src, ""),
             "taxes_included": r.get("taxes_included"), "free_cancel": r.get("free_cancel"),
             "basis": "bed" if (src == "hostelworld" and category_of(r) == "hostel") else ("listing" if category_of(r) == "apartment" else "room")}  # what the price is FOR: a dorm bed (1 guest), a whole listing, a hotel room
        if r.get("member_price_total"):
            o["member_price_total"] = r["member_price_total"]
        if src == "hostelworld" and category_of(r) == "hostel":
            o["unit"] = "dorm bed, 1 guest"
            if r.get("private_night") and r.get("nights"):
                o["private_room_total"] = round(r["private_night"] * r["nights"], 2)
        offers.append(o)
        sellers = r.get("sellers") or {}
        for name, price in sellers.items():  # Kayak / Xotelo list each seller: shown as offers too, never as the main source
            if r.get("nights") and price:
                total = price if src == "kayak" else round(price * r["nights"], 2)
                offers.append({"source": f"{r['source']} > {name}", "price_total": round(total, 2), "price_night": round(total / r["nights"], 2), "link": r.get("link"),
                               "note": "seller shown by " + r["source"], "taxes_included": r.get("taxes_included"), "free_cancel": None, "via": r["source"], "basis": "room"})
    return offers


def _build(rows):
    names = [r["name"] for r in rows]
    top = Counter(names).most_common()
    name = max((n for n, c in top if c == top[0][1]), key=lambda n: (len(n) < 60, len(n)))  # most common spelling, the longest of a tie
    stars = [r["stars"] for r in rows if r.get("stars")]
    ratings = [(r["rating"], r.get("reviews") or 0) for r in rows if r.get("rating")]
    pts = [(num(r.get("lat")), num(r.get("lng"))) for r in rows if num(r.get("lat")) is not None and num(r.get("lng")) is not None]
    lat, lng = [p[0] for p in pts], [p[1] for p in pts]
    offers = _offers(rows)
    main = [o for o in offers if "via" not in o and o["price_total"] and o.get("unit") is None]
    allp = [o for o in offers if o["price_total"] and o.get("unit") is None]
    med = sorted(o["price_total"] for o in main)[len(main) // 2] if main else None
    for o in offers:
        o["suspicious_low"] = bool(med and len(main) >= 3 and o["price_total"] and o.get("unit") is None and o["price_total"] < 0.6 * med)
    for o in offers:  # an offer more than 3x the cheapest OTHER whole-stay offer (HRS: 1998 for a 110 hotel, 12000 for a 340 one) stays listed but never counts for the range
        others = [p["price_total"] for p in main if p is not o]
        o["suspicious_high"] = bool(others and o["price_total"] and o.get("unit") is None and "via" not in o and o["price_total"] > 3 * min(others))
    ok = [o for o in allp if not o["suspicious_low"]] or allp
    best = min(ok, key=lambda o: o["price_total"]) if ok else None
    beds = [o for o in offers if o.get("basis") == "bed" and o["price_total"]]
    best_bed = min(beds, key=lambda o: o["price_total"]) if beds else None
    if best is None and best_bed:
        best = best_bed  # a hostel only listed with dorm beds: its price is the bed (best_basis says so)
    tot = [o["price_total"] for o in main if not o["suspicious_high"]] or [o["price_total"] for o in main]
    cats = Counter(category_of(r) for r in rows)
    category = "hostel" if cats["hostel"] and cats["hostel"] >= cats["hotel"] else ("apartment" if cats["apartment"] and not cats["hotel"] else "hotel")
    weight = sum(w for _, w in ratings)
    lat_, lng_ = (round(sum(lat) / len(lat), 6) if lat else None), (round(sum(lng) / len(lng), 6) if lng else None)
    return {"id": _hash_id(category, name, lat_, lng_), "name": name, "category": category, "kind": Counter(r["kind"] for r in rows).most_common(1)[0][0], "stars": Counter(stars).most_common(1)[0][0] if stars else None,
            "rating": round(sum(v * w for v, w in ratings) / weight, 2) if weight else (round(sum(v for v, _ in ratings) / len(ratings), 2) if ratings else None),
            "reviews": max((r.get("reviews") or 0 for r in rows), default=0) or None, "lat": lat_, "lng": lng_,
            "n_sources": len({src_id(r) for r in rows}), "sources": sorted({r["source"] for r in rows}), "best": best, "best_basis": best["basis"] if best else None,
            "best_bed": best_bed if best_bed is not best else None,
            "price_min": min(tot) if tot else None, "price_max": max(tot) if tot else None, "spread": round(max(tot) / min(tot), 2) if len(tot) > 1 and min(tot) else None,
            "offers": sorted(offers, key=lambda o: o["price_total"] or 9e9), "aliases": sorted(set(names)), "image": pick_image(rows), "images": pick_images(rows),
            "members": [{"source": r["source"], "name": r["name"]} for r in rows]}  # which source row is in this hotel (audit trail, lets a UI show what was matched)


def package(results, city, checkin, checkout, adults=2):
    """Everything a front end needs in ONE object: {meta, hotels}. `meta` = the search (city as typed + resolved place, dates, nights), the status of every source (ok / rows / error / seconds)
    and counts by category; `hotels` = merge() output, one entry per lodging, `category` marks hotel | hostel | apartment, `best_basis` says what the price is for (room | bed | listing)."""
    from datetime import date, datetime, timezone
    hotels = merge(results, city)
    nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    try:
        p = place.resolve(city); where = {"name": p["name_en"], "country": p.get("country"), "lat": p["lat"], "lon": p["lon"]}
    except Exception:
        where = {"name": city}
    return {"meta": {"city": city, "place": where, "checkin": checkin, "checkout": checkout, "nights": nights, "adults": adults,
                     "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                     "sources": [{"source": r["source"], "ok": bool(r.get("rows")), "rows": len(r.get("rows", [])), "error": r.get("error"), "secs": round((r.get("ms") or 0) / 1000, 1)} for r in results],
                     "counts": {"rows": sum(len(r.get("rows", [])) for r in results), "lodgings": len(hotels), "by_category": dict(Counter(h["category"] for h in hotels)),
                                "multi_source": sum(1 for h in hotels if h["n_sources"] > 1)}},
            "hotels": hotels}


if __name__ == "__main__":
    src = sys.argv[1]
    res = json.load(open(src, encoding="utf-8"))
    hotels = merge(res, city=next((r["city"] for r in res if r.get("city")), sys.argv[3] if len(sys.argv) > 3 else ""))
    multi = [h for h in hotels if h["n_sources"] > 1]
    print(f"{sum(len(r.get('rows', [])) for r in res)} rows -> {len(hotels)} hotels, {len(multi)} found by 2+ sources, {sum(1 for h in hotels if h['n_sources'] >= 3)} by 3+")
    if len(sys.argv) > 2 and not sys.argv[2].startswith("--"):
        json.dump(hotels, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
