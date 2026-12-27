"""Abritel (Vrbo France, Expedia group): vacation rentals + apart-hotels, stealth browser. Mostly HTTP 429 from the cloud runner. See expedia_group.py (shared with Hotels.com and Expedia)."""
from expedia_group import search_site


def search(city, checkin, checkout, adults=2):
    return search_site("abritel", city, checkin, checkout, adults)
