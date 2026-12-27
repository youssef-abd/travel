"""Expedia.fr (Expedia group), stealth browser. Works on the PC and on the cloud runner (4 of 4 probe runs). See expedia_group.py."""
from expedia_group import search_site


def search(city, checkin, checkout, adults=2):
    return search_site("expedia", city, checkin, checkout, adults)
