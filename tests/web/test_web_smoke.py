"""Build the web version and check that it starts and plays in a headless browser.

Python errors don't reach the browser console by themselves, so src/main.py must send them there
and log "game: started".

Needs network access (pygbag loads its runtime from a CDN). Run with:
    uv run --group web pytest -m web
"""

import functools
import http.server
import random
import re
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import pygame
import pytest

from blackjack import view
from blackjack.cards import Shoe
from blackjack.storage import MemoryStore
from blackjack.table import Table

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
    command = [sys.executable, "tools/build_web.py"]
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


def test_the_browser_runs_the_pygame_the_desktop_and_tests_use(site, tmp_path):
    """The browser gets pygame-ce from pygbag's CDN. If it moves on, bugs could appear only
    there, so the pin in pyproject.toml has to follow."""
    console = []
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": SIZE[0], "height": SIZE[1]})
        page.on("console", lambda message: console.append(message.text))
        page.goto(site)
        wait_for(page, console, "game: pygame-ce")
        browser.close()
    line = next(line for line in console if line.startswith("game: pygame-ce"))
    assert line == f"game: pygame-ce {pygame.version.ver}"


def test_declared_pictures_are_served(site):
    """The icon, home-screen icon and link preview the page names all load from the build."""
    page = urllib.request.urlopen(site).read().decode()
    names = re.findall(
        r'(?:rel="(?:icon|apple-touch-icon)"[^>]* href|og:image" content)="([^"]+)"', page
    )
    assert len(names) == 3, names
    for name in names:
        name = name.removeprefix("https://deuvarney.github.io/Blackjack_Python/")
        with urllib.request.urlopen(site + name) as reply:
            assert reply.status == 200 and reply.headers["Content-Type"] == "image/png", name


def test_web_build_starts(site, tmp_path):
    shot = tmp_path / "screen.png"
    console = []
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": SIZE[0], "height": SIZE[1]})
        page.on("console", lambda message: console.append(message.text))
        page.goto(site)

        # No click: the page must start the game by itself and clear its loading screen.
        deadline = time.monotonic() + 60
        while page.locator("#splash").is_visible() or felt_share(page, shot) < 0.2:
            assert time.monotonic() < deadline, "the game never appeared:\n" + "\n".join(console)
            page.wait_for_timeout(250)

        # Give a crash in the first frames time to show up. A crashed game leaves its last
        # frame on screen, so only the console can tell.
        page.wait_for_timeout(2000)
        assert any("game: started" in line for line in console), "main.py doesn't report errors"
        # A screen reader is told what is on the table, in the page's live region.
        assert "Place your bet" in page.inner_text("#live")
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


def wait_for_table(page, tmp_path, console):
    deadline = time.monotonic() + 60
    shot = tmp_path / "offline.png"
    while page.locator("#splash").is_visible() or felt_share(page, shot) < 0.2:
        assert time.monotonic() < deadline, "the game never appeared:\n" + "\n".join(console)
        page.wait_for_timeout(250)


def wait_for(page, console, text, seconds=90):
    """Wait for a console line. Playwright only hands over events while it is being called."""
    deadline = time.monotonic() + seconds
    while not any(text in line for line in console):
        assert time.monotonic() < deadline, f"never saw {text!r}:\n" + "\n".join(console)
        page.wait_for_timeout(250)


def test_the_game_starts_with_no_connection_after_one_visit(site, tmp_path):
    console = []
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(viewport={"width": SIZE[0], "height": SIZE[1]})
        first = context.new_page()
        first.on("console", lambda message: console.append(message.text))
        first.goto(site)
        wait_for(first, console, "offline: ready")
        first.close()

        context.set_offline(True)
        page = context.new_page()
        later = []
        page.on("console", lambda message: later.append(message.text))
        page.goto(site)
        wait_for_table(page, tmp_path, later)
        assert any("game: started" in line for line in later)
        assert not [line for line in later if "Traceback" in line]
        browser.close()


def test_a_new_version_is_offered_and_waits_to_be_accepted(site, tmp_path):
    worker = ROOT / "src" / "build" / "web" / "sw.js"
    original = worker.read_text()
    console = []
    try:
        with sync_api.sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context(viewport={"width": SIZE[0], "height": SIZE[1]})
            page = context.new_page()
            page.on("console", lambda message: console.append(message.text))
            page.goto(site)
            wait_for(page, console, "offline: ready")
            assert not page.locator("#update").is_visible()

            # The site is deployed again with a new version of the game.
            worker.write_text(re.sub(r'VERSION = "\w+"', 'VERSION = "next"', original))
            page.reload()  # The page looks for a new version when it opens.
            page.locator("#update").wait_for(state="visible", timeout=60_000)
            # Downloaded beside the version being played, which stays in use until accepted.
            shells = [n for n in page.evaluate("caches.keys()") if n.startswith("blackjack-shell-")]
            assert len(shells) == 2, shells

            page.locator("#update .now").click()
            deadline = time.monotonic() + 30
            while True:
                page.wait_for_timeout(250)
                try:  # The page reloads once the new worker takes over.
                    names = page.evaluate("caches.keys()")
                except sync_api.Error:
                    continue
                shells = [n for n in names if n.startswith("blackjack-shell-")]
                if shells == ["blackjack-shell-next"]:
                    break
                assert time.monotonic() < deadline, names
            browser.close()
    finally:
        worker.write_text(original)


def test_a_hand_can_be_played_when_the_browser_refuses_to_save(site, tmp_path):
    console = []
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": SIZE[0], "height": SIZE[1]})
        page.on("console", lambda message: console.append(message.text))
        page.add_init_script(  # What a full or switched-off store does.
            "Storage.prototype.setItem = function () { throw new Error('QuotaExceededError'); }"
        )
        page.goto(site)
        wait_for_table(page, tmp_path, console)
        page.mouse.click(*DEAL, delay=200)
        page.wait_for_timeout(1500)
        page.keyboard.press("s")
        page.wait_for_timeout(8000)
        assert not [line for line in console if "Traceback" in line], "\n".join(console)
        assert page.evaluate("localStorage.getItem('blackjack.v1')") is None
        browser.close()


def test_a_phone_held_sideways_gets_the_whole_screen_for_the_table(site):
    """A Pixel 7 Pro in landscape is 892x412: the shorter table fills its height, where the 4:3
    one would leave bars of nearly a third of the width at each side."""
    console = []
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(
            viewport={"width": 892, "height": 412}, device_scale_factor=2.625, has_touch=True
        )
        page.on("console", lambda message: console.append(message.text))
        page.goto(site)
        wait_for(page, console, "game: started")
        measure = """() => { const c = document.getElementById('canvas').getBoundingClientRect();
                           return [c.width, c.height, innerWidth, innerHeight]; }"""
        deadline = time.monotonic() + 60
        while True:  # The page takes a moment, slower on a busy machine, to size the canvas.
            width, height, across, down = page.evaluate(measure)
            if abs(width / height - 1024 / 570) < 0.04 or time.monotonic() > deadline:
                break
            page.evaluate("window.dispatchEvent(new Event('resize'))")  # In case one was missed.
            page.wait_for_timeout(500)
        browser.close()
    assert down == 412 and height == pytest.approx(412, abs=1)
    assert width / height == pytest.approx(1024 / 570, rel=0.02)
