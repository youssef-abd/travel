"""Why does Google Hotels give 0 rows on the runner? Runs the adapter's own flow once and prints what the first card says (language, prices)."""
import html, re, google_hotels as g
for attempt in range(2):
    try:
        page_html, why = g._attempt("Paris", "2027-02-10", "2027-02-12", 2)
    except Exception as e:
        print("GDIAG attempt", attempt, "EXC", type(e).__name__, str(e)[:200]); continue
    cards = page_html.count('<a class="PVOOXe"')
    print("GDIAG attempt", attempt, "why=", why, "len", len(page_html), "cards", cards)
    if not cards:
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>|<style.*?</style>", "", page_html, flags=re.S)))[:300]
        print("GDIAG text:", t); continue
    b = page_html.split('<a class="PVOOXe"')[1]
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " | ", b[:9000]))).replace("\xa0", " ").replace("\u202f", " ")
    t = re.sub(r"(\| )+", "| ", t)
    print("GDIAG card text:", t[:600])
    print("GDIAG aria:", re.findall(r'aria-label="([^"]{0,90})"', b[:20000])[:6])
    print("GDIAG parse:", len(g.parse(page_html, "2027-02-10", "2027-02-12", 2)))
    break
