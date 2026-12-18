"""Scrapling StealthyFetcher against the sources that block plain and plain-browser access."""
import datetime, re
from scrapling.fetchers import StealthyFetcher

d = datetime.date.today() + datetime.timedelta(days=21)
URLS = {
    "omio": "https://www.omio.fr/",
    "blablacar": f"https://www.blablacar.fr/search?fn=Lyon%2C+France&tn=Barcelone%2C+Espagne&db={d}&seats=1&search_origin=BUS_HOME&transport_type=BUS",
    "trainline": f"https://www.thetrainline.com/book/results?journeySearchType=single&origin=urn%3Atrainline%3Ageneric%3Aloc%3A4676&destination=urn%3Atrainline%3Ageneric%3Aloc%3A6625&outwardDate={d}T08%3A00%3A00&outwardDateType=departAfter&selectedTab=train&lang=fr",
    "sncf": "https://www.sncf-connect.com/",
}
for name, url in URLS.items():
    for solve in (True,):
        try:
            p = StealthyFetcher.fetch(url, headless=False, solve_cloudflare=solve, network_idle=True, timeout=90000)
            text = p.get_all_text() if hasattr(p, "get_all_text") else str(p.body)
            title = (p.css("title::text").get() or "")[:60]
            ch = re.findall(r"just a moment|captcha|datadome|restreint|access denied|robot", text[:3000], re.I)
            eur = re.findall(r"\d+[,.]?\d*\s?€|€\s?\d+", text)
            print(f"{name:10} status={p.status} title={title!r} len={len(text)} challenge={ch[:3]} euros={len(eur)} {eur[:4]}", flush=True)
        except Exception as e:
            print(f"{name:10} ERR {str(e)[:150]}", flush=True)
