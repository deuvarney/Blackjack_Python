import os
import random

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pytest  # noqa: E402

from blackjack.cards import Card, Deck  # noqa: E402
from blackjack.round import Round  # noqa: E402


def card(text):
    """ "10H" or "A" (spades)."""
    if text[-1] in "CSHD":
        return Card(text[:-1], text[-1])
    return Card(text, "S")


@pytest.fixture
def stacked_round():
    """A round dealt from a stacked deck: player, dealer, player, then hits."""

    def deal(*cards):
        return Round(Deck(random.Random(1), [card(c) for c in cards]))

    return deal
