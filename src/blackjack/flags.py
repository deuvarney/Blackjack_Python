"""Feature flags: features that are built but switched on only when asked for.

    python src/main.py --flags high_stakes,adaptive_quality
    https://.../?flags=high_stakes,-portraits_v2        (a leading - or no- switches one off)
    BLACKJACK_FLAGS=high_stakes python src/main.py

Every flag is listed here with its default, so a new feature starts as one line in FLAGS and an
`if flags["name"]` where it plugs in. When a feature is finished, make it the default; when it
has been the default for a while, delete the flag and the old way. Nothing is saved: a flag lasts
as long as the address or command that set it.
"""

from typing import NamedTuple


class Flag(NamedTuple):
    default: bool
    summary: str
    issue: int  # The GitHub issue the feature belongs to.


FLAGS = {
    "adaptive_quality": Flag(False, "Lower the drawing quality while frames are running slow", 51),
    "high_stakes": Flag(False, "Tables with higher limits that unlock as the bankroll grows", 27),
    "portraits_v2": Flag(
        True, "New, more mature portraits whose heads always lean out of their frames", 40
    ),
}


class Flags:
    def __init__(self, names=()):
        """names are "flag" to switch one on and "-flag" or "no-flag" to switch it off."""
        self.values = {name: flag.default for name, flag in FLAGS.items()}
        self.unknown = []
        for item in names:
            item = item.strip().replace("-", "_")
            if not item.strip("_"):
                continue
            off = item.startswith(("_", "no_"))
            name = item.removeprefix("no_").lstrip("_")
            if name in self.values:
                self.values[name] = not off
            else:
                self.unknown.append(name)

    def __getitem__(self, name):
        return self.values[name]  # A misspelt name in the code is an error, not a silent False.

    def on(self):
        return [name for name, value in self.values.items() if value]

    @classmethod
    def parse(cls, text):
        """From "a,b,-c". Empty parts are ignored."""
        return cls(part for part in (text or "").split(",") if part.strip())
