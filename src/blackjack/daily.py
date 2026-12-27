"""The daily challenge: twenty hands from a fresh bankroll, on a shoe shuffled the same way for
everyone on the same day. Only the first try of a day goes in the record."""

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

HANDS = 20
BANKROLL = 100_000  # $1,000, in cents.
KEEP = 60  # Days of scores kept in the save.


def shoe_rng(day):
    """The random generator that shuffles the day's shoe. Text seeds don't depend on the
    Python version or on hash randomisation."""
    return random.Random(f"blackjack-daily-{day.isoformat()}")


@dataclass
class Daily:
    """One run of the challenge. own holds the player's table while it is away."""

    day: date
    first: bool  # Whether this is the day's first try, the one that is recorded.
    own: dict = field(repr=False)
    hands: int = 0
    finished: bool = False
    final: int = 0

    @property
    def hand_number(self):
        """The hand being played or about to be, counting from 1."""
        return min(self.hands + 1, HANDS)


def clean(saved):
    """The scores from a save file, ignoring anything that is not a date with whole cents."""
    scores = {}
    if isinstance(saved, dict):
        for key, value in saved.items():
            try:
                day = date.fromisoformat(key)
            except (TypeError, ValueError):
                continue
            if type(value) is int and value >= 0:
                scores[day.isoformat()] = value
    return dict(sorted(scores.items())[-KEEP:])


def streak(scores, today):
    """Days in a row played up to today. A day not yet played today doesn't end it."""
    day = today if today.isoformat() in scores else today - timedelta(days=1)
    count = 0
    while day.isoformat() in scores:
        count += 1
        day -= timedelta(days=1)
    return count


def recent(scores, today, days=7):
    """(day, score or None) for the last days, today last."""
    span = [today - timedelta(days=back) for back in range(days - 1, -1, -1)]
    return [(day, scores.get(day.isoformat())) for day in span]
