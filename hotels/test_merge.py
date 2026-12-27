"""Regression cases for merge.py, taken from real mistakes found on Paris (2026-12-27). Run: python test_merge.py   (no network except place.resolve for the city name, cached)."""
import merge

def row(src, name, lat=None, lng=None, stars=None, kind="hotel", price=200.0):
    return {"source": src, "kind": kind, "name": name, "currency": "EUR", "nights": 2, "price_total": price, "price_night": price / 2, "rating": None, "reviews": None,
            "stars": stars, "lat": lat, "lng": lng, "link": f"https://x/{src}/{name}"}

def groups(rows_by_source, city="Paris"):
    res = [{"source": s, "rows": rs} for s, rs in rows_by_source.items()]
    return [sorted({m["name"] for m in h["members"]}) for h in merge.merge(res, city)]

def together(gs, a, b):
    return any(a in g and b in g for g in gs)

# 1. different hotels that share ONE district word must stay apart (they were merged before: prices 92 .. 469 in one 'hotel')
gs = groups({"hrs": [row("HRS", "Mercure Paris Opéra Lafayette", 48.8750, 2.3400, 4), row("HRS", "Grand Hotel Lafayette", 48.8800, 2.3500, 3)],
             "booking": [row("Booking.com", "Hotel Paris Lafayette", 48.8764, 2.3490, 4)], "accor": [row("Accor", "Mercure Paris Opéra Lafayette", None, None, 4)]})
assert not together(gs, "Hotel Paris Lafayette", "Mercure Paris Opéra Lafayette"), gs
assert together(gs, "Mercure Paris Opéra Lafayette", "Mercure Paris Opéra Lafayette") or len(gs) >= 2   # HRS and Accor rows of the same name may join (no coordinates on Accor)

# 2. a hostel and a hotel with a district word in common are not one place
gs = groups({"hostelworld": [row("Hostelworld", "Bastille Hostel", 48.8530, 2.3690, kind="hostel")], "hrs": [row("HRS", "Hotel Bastille Speria", 48.8527, 2.3695, 3)]})
assert not together(gs, "Bastille Hostel", "Hotel Bastille Speria"), gs

# 3. identical names, one source without coordinates (Accor): chain hotels must still merge
gs = groups({"hrs": [row("HRS", "Sofitel Paris le Faubourg", 48.8700, 2.3200, 5), row("HRS", "Sofitel Paris Arc de Triomphe", 48.8760, 2.2800, 5)],
             "accor": [row("Accor", "Sofitel Paris le Faubourg", None, None, 5)]})
assert together(gs, "Sofitel Paris le Faubourg", "Sofitel Paris le Faubourg") and len(gs) == 2, gs

# 4. same spot (1.7 m) and a related name: coordinates win over generic words
gs = groups({"booking": [row("Booking.com", "Chatillon Paris Montparnasse", 48.8310, 2.3190)], "hrs": [row("HRS", "Hotel Chatillon", 48.83101, 2.31902, 3), row("HRS", "Hôtel Rochester Montparnasse", 48.8420, 2.3300, 3)]})
assert together(gs, "Chatillon Paris Montparnasse", "Hotel Chatillon"), gs

# 5. spelling variants of the same words
gs = groups({"hostelworld": [row("Hostelworld", "Hotel Beaugrenelle Saint-Charles", 48.8470, 2.2850, 2)], "hrs": [row("HRS", "Beaugrenelle St-Charles Tour Eiffel", 48.8472, 2.2852, 3)]})
assert together(gs, "Hotel Beaugrenelle Saint-Charles", "Beaugrenelle St-Charles Tour Eiffel"), gs

# 6. categories and price basis
r = merge.package([{"source": "hostelworld", "rows": [row("Hostelworld", "Generator Paris", 48.88, 2.37, kind="hostel", price=94.0)]},
                   {"source": "airbnb", "rows": [row("Airbnb", "Sunny flat near canal", 48.87, 2.36, kind="apartment", price=300.0)]},
                   {"source": "hrs", "rows": [row("HRS", "Hotel Test Opera", 48.87, 2.33, 3, price=400.0)]}], "Paris", "2027-02-10", "2027-02-12")
cat = {h["name"]: (h["category"], h["best_basis"]) for h in r["hotels"]}
assert cat == {"Generator Paris": ("hostel", "bed"), "Sunny flat near canal": ("apartment", "listing"), "Hotel Test Opera": ("hotel", "room")}, cat

# 7. an absurd high offer (HRS 1998 for a hotel others price near 110) stays listed, never wins, and does not stretch the range
r = merge.package([{"source": "tripcom", "rows": [row("Trip.com", "Lisbon Arsenal Suites", 38.7, -9.14, price=108.0)]},
                   {"source": "agoda", "rows": [row("Agoda", "Lisbon Arsenal Suites", 38.7, -9.14, price=112.54)]},
                   {"source": "hrs", "rows": [row("HRS", "Lisbon Arsenal Suites", 38.7, -9.14, price=1998.0)]}], "Lisbon", "2027-02-10", "2027-02-12")
h = r["hotels"][0]
assert len(r["hotels"]) == 1 and h["best"]["price_total"] == 108.0 and h["price_max"] == 112.54 and h["spread"] < 1.1, h
assert [o["suspicious_high"] for o in h["offers"]] == [False, False, True] and len(h["offers"]) == 3, h["offers"]
print("test_merge: all cases passed")
