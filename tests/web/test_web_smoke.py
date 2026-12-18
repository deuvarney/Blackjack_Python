"""Build the web version and check that it starts and plays in a headless browser.

Python errors don't reach the browser console by themselves, so src/main.py must send them there
and log "game: started" (see the skill's references/tooling.md).

Needs network access (pygbag loads its runtime from a CDN). Run with:
    uv run --group web pytest -m web
"""

import functools
import http.server
import random
import subprocess
import sys
import threading
import time
from pathlib import Path

import pygame
import pytest

from blackjack import view
from blackjack.cards import Shoe
from blackjack.storage import MemoryStore
from blackjack.table import Table

# Set this for the game.
TITLE = "Blackjack"

ROOT = Path(__file__).resolve().parents[2]
SIZE = view.SIZE
DEAL = next(
    button.rect.center
    for button in view.buttons(Table(Shoe(random.Random(1)), MemoryStore()))
    if button.name == "deal"
)

sync_api = pytest.importorskip("playwright.sync_api")
pytestmark = pytest.mark.web


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def site():
    command = [sys.executable, "-m", "pygbag", "--title", TITLE, "--build", "src/main.py"]
    subprocess.run(command, cwd=ROOT, check=True, capture_output=True)
    handler = functools.partial(QuietHandler, directory=str(ROOT / "src" / "build" / "web"))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()


def felt_share(page, path):
    """The share of sampled screen pixels that look like the table's violet felt."""
    page.screenshot(path=path)
    image = pygame.image.load(str(path))
    points = [(x, y) for x in range(0, SIZE[0], 8) for y in range(0, SIZE[1], 8)]
    violet = 0
    for point in points:
        red, green, blue = image.get_at(point)[:3]
        violet += blue > red + 20 and blue > green + 30
    return violet / len(points)


def test_web_build_starts(site, tmp_path):
    shot = tmp_path / "screen.png"
    console = []
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": SIZE[0], "height": SIZE[1]})
        page.on("console", lambda message: console.append(message.text))
        page.goto(site)

        deadline = time.monotonic() + 60
        while felt_share(page, shot) < 0.2:
            assert time.monotonic() < deadline, "the game never appeared:\n" + "\n".join(console)
            page.mouse.click(1, 1, delay=200)  # The browser waits for a click before starting.
            page.wait_for_timeout(250)

        # Give a crash in the first frames time to show up. A crashed game leaves its last
        # frame on screen, so only the console can tell.
        page.wait_for_timeout(2000)
        assert any("game: started" in line for line in console), "main.py doesn't report errors"
        # Deal a hand. The bankroll is then saved in the browser.
        page.mouse.click(*DEAL, delay=200)
        deadline = time.monotonic() + 15
        while not page.evaluate("localStorage.getItem('blackjack.v1')"):
            assert time.monotonic() < deadline, "nothing was saved:\n" + "\n".join(console)
            page.wait_for_timeout(250)
        page.keyboard.press("s")
        page.wait_for_timeout(1000)
        errors = [line for line in console if "Traceback" in line]
        assert not errors, "\n".join(errors)
        browser.close()
