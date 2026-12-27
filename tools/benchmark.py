"""How long a frame takes, and where the time goes. Run before and after a speed change.

uv run python tools/benchmark.py [--frames N] [--flags a,-b]

Measures CPU time of the process, which is steadier than the clock on a busy machine. Draws with SDL's dummy driver, so there is no window and no GPU: the numbers are for comparing
one version with another on the same machine, not for what a player will see. The browser is
slower. Median is the typical frame; p95 is the slow one a player notices as a stutter.
"""

import argparse
import os
import statistics
import sys
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from blackjack import view  # noqa: E402
from blackjack.flags import Flags  # noqa: E402
from blackjack.game import Game  # noqa: E402
from blackjack.storage import MemoryStore  # noqa: E402

SECTIONS = ["dealer", "computer_players", "cards", "badges", "top_bar", "money"]
SPENT = dict.fromkeys(SECTIONS, 0.0)  # Seconds spent in each so far.


def timed(sections):
    """Wrap the View methods that draw each part, to add up what each costs in sections."""
    for name in SECTIONS:
        original = getattr(view.View, name)

        def wrapper(self, *args, _original=original, _name=name, **kwargs):
            start = time.process_time()
            result = _original(self, *args, **kwargs)
            sections[_name] += time.process_time() - start
            return result

        setattr(view.View, name, wrapper)


def run(game, frames, label):
    before = dict(SPENT)
    times = []
    for _ in range(frames):
        start = time.process_time()
        game.update(1 / 60)
        times.append((time.process_time() - start) * 1000)
    ordered = sorted(times)
    parts = ", ".join(
        f"{name} {(SPENT[name] - before[name]) / frames * 1000:.1f}" for name in SECTIONS
    )
    print(
        f"{label:<9} median {statistics.median(times):5.1f} ms   p95 {ordered[int(frames * 0.95)]:5.1f}"
        f"   worst {ordered[-1]:5.1f}   ({parts})"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", type=int, default=300)
    parser.add_argument("--flags", default="")
    arguments = parser.parse_args()
    frames, flags = arguments.frames, arguments.flags
    timed(SPENT)
    game = Game(store=MemoryStore(), flags=Flags.parse(flags))
    game.table.configure("bots", 4)
    print(
        f"{frames} frames per row; ms per frame; the brackets are ms per frame spent in each part"
    )
    run(game, 30, "warm-up")  # Caches fill on the first frames.
    run(game, frames, "idle")
    game.press("deal")
    run(game, frames, "dealing")
