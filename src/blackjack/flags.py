"""Feature flags: features that are built but switched on only when asked for.

    python src/main.py --flags high_stakes,adaptive_quality
    https://.../?flags=high_stakes,-portraits_v2        (a leading - or no- switches one off)
    BLACKJACK_FLAGS=high_stakes python src/main.py

Every flag is listed here with its default, so a new feature starts as one line in FLAGS and an
`if flags["name"]` where it plugs in. When a feature is finished, make it the default; when it
has been the default for a while, delete the flag and the old way.

The player can switch each one in Settings > Features, and that choice is saved with the game.
A flag named in the address, the command line or BLACKJACK_FLAGS is pinned: it wins over the
saved choice, and the screen says so.
"""

from typing import NamedTuple


class Flag(NamedTuple):
    default: bool
    summary: str
    issue: int  # The GitHub issue the feature belongs to.
    title: str = ""  # What Settings calls it.


FLAGS = {
    "adaptive_quality": Flag(
        False, "Lower the drawing quality while frames are running slow", 51, "Adaptive quality"
    ),
    "high_stakes": Flag(
        True, "Tables with higher limits that unlock as the bankroll grows", 27, "Higher stakes"
    ),
    "wide_layout": Flag(
        True,
        "A shorter table with bigger controls for phones held sideways and other wide screens",
        91,
        "Wide-screen layout",
    ),
    "rule_options": Flag(
        True,
        "Choose the number of decks, whether the dealer hits soft 17 and whether you may surrender",
        93,
        "Table rules",
    ),
    "counting_practice": Flag(
        True, "Show the Hi-Lo running count, or practise keeping it yourself", 94, "Card counting"
    ),
    "daily_challenge": Flag(
        True,
        "A daily challenge: twenty hands on a shoe shuffled the same for everyone",
        95,
        "Daily challenge",
    ),
    "accessibility": Flag(
        True, "Menus by keyboard, and the table in words for a screen reader", 97, "Accessibility"
    ),
    "how_to_play": Flag(
        True,
        "A ? button next to the settings that explains the game and its keys",
        92,
        "How to play",
    ),
    "portraits_v2": Flag(
        True,
        "New, more mature portraits whose heads always lean out of their frames",
        40,
        "New portraits",
    ),
}


class Flags:
    def __init__(self, names=()):
        """names are "flag" to switch one on and "-flag" or "no-flag" to switch it off."""
        self.values = {name: flag.default for name, flag in FLAGS.items()}
        self.unknown = []
        self.pinned = set()  # Named by the address or the command line.
        for item in names:
            item = item.strip().replace("-", "_")
            if not item.strip("_"):
                continue
            off = item.startswith(("_", "no_"))
            name = item.removeprefix("no_").lstrip("_")
            if name in self.values:
                self.values[name] = not off
                self.pinned.add(name)
            else:
                self.unknown.append(name)

    def __getitem__(self, name):
        return self.values[name]  # A misspelt name in the code is an error, not a silent False.

    def adopt(self, saved):
        """Take the player's saved choices, except for flags that were named explicitly."""
        if isinstance(saved, dict):
            for name, value in saved.items():
                if name in self.values and name not in self.pinned and isinstance(value, bool):
                    self.values[name] = value

    def set(self, name, value):
        self.values[name] = bool(value)

    def on(self):
        return [name for name, value in self.values.items() if value]

    @classmethod
    def parse(cls, text):
        """From "a,b,-c". Empty parts are ignored."""
        return cls(part for part in (text or "").split(",") if part.strip())
