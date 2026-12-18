"""A real Chrome on its own never-logged-in profile, driven over its local debug port. Used only to refresh site sessions (cookies, request templates)."""
import os, socket, subprocess, time
from playwright.sync_api import sync_playwright

PORT = 9445
PROFILE = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "travel-app", "chrome")
CHROME = [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
          os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")]
COOKIE = ("J'ai compris !", "Tout accepter", "Accepter et fermer", "Accepter", "Accept all", "Agree and close")


def _up():
    try:
        socket.create_connection(("127.0.0.1", PORT), timeout=1).close()
        return True
    except OSError:
        return False


def session():
    """-> (playwright, browser, context). Caller closes browser and stops playwright."""
    if not _up():
        exe = next(p for p in CHROME if os.path.exists(p))
        os.makedirs(PROFILE, exist_ok=True)
        subprocess.Popen([exe, f"--remote-debugging-port={PORT}", f"--user-data-dir={PROFILE}", "--no-first-run", "--window-size=1280,900", "about:blank"])
        for _ in range(25):
            if _up():
                break
            time.sleep(1)
    pw = sync_playwright().start()
    b = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{PORT}")
    return pw, b, b.contexts[0]


def accept_cookies(page):
    for t in COOKIE:
        try:
            page.get_by_role("button", name=t, exact=True).first.click(timeout=1500)
            return
        except Exception:
            pass
