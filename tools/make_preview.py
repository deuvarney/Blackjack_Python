"""Take the pictures of the table: web/preview.png for link previews and docs/table.png for the README.

Builds the web version and deals a hand in a headless browser, which starts with no saved game.
Needs network access (pygbag loads its runtime from a CDN).

uv run --group web python tools/make_preview.py
"""

import functools
import http.server
import subprocess
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
# The hand is dealt at random, so run it again if the picture isn't a good one.
SHOTS = {"docs/table.png": (1280, 800), "web/preview.png": (1200, 630)}  # The preview is 1.91:1.


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


if __name__ == "__main__":
    subprocess.run([sys.executable, "tools/build_web.py"], cwd=ROOT, check=True)
    handler = functools.partial(QuietHandler, directory=str(ROOT / "src" / "build" / "web"))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for path, (width, height) in SHOTS.items():
            page = browser.new_page(viewport={"width": width, "height": height})
            page.goto(f"http://127.0.0.1:{server.server_port}/")
            page.wait_for_selector("#splash", state="hidden", timeout=90_000)
            page.wait_for_timeout(1500)
            page.keyboard.press("Enter")  # Deal.
            page.wait_for_timeout(6000)
            page.screenshot(path=ROOT / path)
            page.close()
        browser.close()
    server.shutdown()
