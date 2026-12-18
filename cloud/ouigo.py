"""Ouigo: stations typed into the home form, then the price calendar is read from the page (first look: save the text)."""
import time
from base import consent, fetch


def search(origin, dest, date):
    box = {}

    def act(page):
        time.sleep(5); consent(page); time.sleep(1)
        page.get_by_text("Gare, ville").first.click(force=True); page.keyboard.type(origin, delay=120); time.sleep(3)
        page.get_by_text(origin + " Part Dieu" if origin.lower() == "lyon" else origin, exact=False).first.click(force=True); time.sleep(2)
        page.keyboard.type(dest, delay=120); time.sleep(3)
        page.get_by_text(dest, exact=False).first.click(force=True); time.sleep(10)
        page.screenshot(path="res_ouigo_cal.png")
        box["text"] = page.inner_text("body"); box["link"] = page.url

    fetch("https://www.ouigo.com/", act)
    return [], "URL " + box.get("link", "") + "\n" + box.get("text", "")
