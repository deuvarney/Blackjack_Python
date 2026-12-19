"""Build the browser version into src/build/web. The tests and the pages workflow both use this.

uv run python tools/build_web.py
"""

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

if __name__ == "__main__":
    command = [sys.executable, "-m", "pygbag", *OPTIONS, "--build", "src/main.py"]
    sys.exit(subprocess.run(command, cwd=ROOT).returncode)
