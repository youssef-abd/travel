"""Probe: Hotels.com / Expedia search page in the stealth browser, parsed with the Abritel parser (same Expedia-group markup). python eg_probe.py hotelscom|expedia"""
import os, re, sys, time
from browser import capture
import expedia_group
site = sys.argv[1]
url = {"hotelscom": "https://fr.hotels.com/Hotel-Search", "expedia": "https://www.expedia.fr/Hotel-Search"}[site] + "?destination=Lyon&startDate=2027-02-10&endDate=2027-02-12&adults=2&rooms=1&sort=RECOMMENDED"
t = time.time()
try:
    html, _ = capture(url, wait=22)
    rows = expedia_group.parse(html, site, "2027-02-10", "2027-02-12", 2, url)
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    print(f"VERDICT {site} headful={bool(os.environ.get('HOTELS_HEADFUL'))} cards={html.count('data-stid=\"lodging-card-responsive\"')} rows={len(rows)} secs={int(time.time()-t)} title={re.findall(r'<title>(.*?)</title>', html)[:1]} robot={bool(re.search(r'(?i)captcha|robot', text[:3000]))}")
except Exception as e:
    print(f"VERDICT {site} headful={bool(os.environ.get('HOTELS_HEADFUL'))} rows=0 secs={int(time.time()-t)} error={type(e).__name__}: {str(e)[:150]}")
