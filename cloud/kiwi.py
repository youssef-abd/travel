"""Kiwi.com flights (one way): the results page opens from a link and the page itself calls its GraphQL 'SearchOneWayItinerariesQuery'; that JSON is read."""
import json, os, re, time
from base import consent, fetch
from airports import code

SLUGS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "kiwi_slugs.json")))  # IATA city code -> kiwi.com place slug (city-country)
HOST = "api.skypicker.com/umbrella/v2/graphql"


def parse(items, link):
    rows = []
    for it in items:
        segs = [s["segment"] for s in it["sector"]["sectorSegments"]]
        fl = [s for s in segs if s.get("type") == "FLIGHT"] or segs
        carriers = []
        for s in fl:
            n = s["carrier"]["name"]
            if n not in carriers:
                carriers.append(n)
        rows.append({"source": "Kiwi", "mode": "plane", "depart": segs[0]["source"]["localTime"][:16], "arrive": segs[-1]["destination"]["localTime"][:16],
                     "minutes": int(it["sector"]["duration"]) // 60, "price": float(it["price"]["amount"]), "changes": max(0, len(fl) - 1),
                     "label": " + ".join(carriers[:3]), "link": link})
    return rows


def search(origin, dest, date):
    a, b = code(origin), code(dest)
    if a not in SLUGS or b not in SLUGS:
        raise LookupError(f"Kiwi: no place name saved for {a if a not in SLUGS else b}")
    tail = f"search/results/{SLUGS[a]}/{SLUGS[b]}/{date}/no-return/"
    link = "https://www.kiwi.com/fr/" + tail
    box = {"items": {}, "text": "", "log": []}

    def act(page):
        def on(r):
            if HOST in r.url and "SearchOneWayItineraries" in r.url:
                try:
                    for it in json.loads(r.text())["data"]["onewayItineraries"]["itineraries"]:
                        box["items"][it["id"]] = it
                except Exception:
                    pass
        page.on("response", on)
        for u in (link, "https://www.kiwi.com/en/" + tail + "?currency=EUR"):  # French site is priced in euros; the English one only if asked
            if u != link:
                page.goto(u)
            time.sleep(10); consent(page, ("Accepter", "Accept", "Tout accepter")); time.sleep(8)
            for _ in range(8):
                if box["items"]:
                    break
                time.sleep(5)
            time.sleep(6)
            box["text"] = page.inner_text("body")
            box["log"].append(f"{u} -> {page.url} items={len(box['items'])} euro={'€' in box['text']} text={box['text'][:300]!r}")
            if box["items"] and ("€" in box["text"] or "$" in box["text"]):
                break
            box["items"] = {}
        try: page.screenshot(path="res_kiwi.png", timeout=8000)
        except Exception: pass

    fetch(link, act, solve_cf=False)
    if not box["items"]:
        open("res_kiwi.txt", "w", encoding="utf-8").write("\n".join(box["log"]))  # debug sample for the artifact
        raise LookupError(f"Kiwi: no flights returned for {a} → {b} on {date}")
    rows = parse(list(box["items"].values()), link)
    if "€" not in box["text"]:  # the page is priced by the runner's region: dollars are converted to euros by the caller (like Rail Europe)
        if "$" not in box["text"]:
            raise RuntimeError("Kiwi priced in an unknown currency; rows dropped")
        for r in rows:
            r["currency"] = "USD"
    return rows, f"{len(box['items'])} itineraries"
