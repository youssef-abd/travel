"""Hotels.com (Expedia group), stealth browser. PC only: the cloud runner gets HTTP 429. See expedia_group.py."""
from expedia_group import search_site


def search(city, checkin, checkout, adults=2):
    return search_site("hotelscom", city, checkin, checkout, adults)
