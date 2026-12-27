"""Build the browser version into src/build/web. The tests and the pages workflow both use this.

uv run python tools/build_web.py
"""

import hashlib
import importlib.metadata
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

OPTIONS = [
    "--title", "Blackjack",
    "--template", "web/page.tmpl",  # Our loading screen.
    "--icon", "web/icon.png",
    "--ume_block", "0",  # Start without waiting for a click.
]  # fmt: skip

# Files from web/ that sit beside the page: pygbag copies only the icon it is given.
EXTRAS = [
    "apple-touch-icon.png",
    "preview.png",
    "manifest.webmanifest",
    "icon-192.png",
    "icon-512.png",
    "icon-maskable-512.png",
]
# What the service worker keeps for offline play: the page, the game and the pictures that
# the page and the manifest use. The runtime pygbag loads from its CDN is kept as it arrives.
SHELL_FILES = [
    "./",
    "src.tar.gz",
    "favicon.png",
    "apple-touch-icon.png",
    "manifest.webmanifest",
    "icon-192.png",
    "icon-512.png",
    "icon-maskable-512.png",
]


def version():
    """A short hash of everything the player's copy is made from. The archive pygbag writes
    differs on every build (it holds file dates), so the sources are hashed instead."""
    digest = hashlib.sha256(importlib.metadata.version("pygbag").encode())
    for folder in ("src", "web"):
        for path in sorted((ROOT / folder).rglob("*")):
            parts = path.relative_to(ROOT).parts
            if path.is_file() and "build" not in parts and "__pycache__" not in parts:
                digest.update("/".join(parts).encode())
                digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


def service_worker():
    """web/sw.js with the version of the game and the files to keep filled in. The browser sees
    a new worker, and the player is offered an update, only when the version changes."""
    text = (ROOT / "web" / "sw.js").read_text()
    text = text.replace("__VERSION__", version())
    return text.replace("__SHELL_FILES__", json.dumps(SHELL_FILES))


if __name__ == "__main__":
    command = [sys.executable, "-m", "pygbag", *OPTIONS, "--build", "src/main.py"]
    code = subprocess.run(command, cwd=ROOT).returncode
    if code == 0:
        site = ROOT / "src" / "build" / "web"
        for name in EXTRAS:
            shutil.copy(ROOT / "web" / name, site / name)
        (site / "sw.js").write_text(service_worker())
    sys.exit(code)
