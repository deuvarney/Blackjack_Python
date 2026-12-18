"""Cards and the deck they are dealt from."""

import random
from typing import NamedTuple

RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")
SUITS = ("C", "S", "H", "D")


class Card(NamedTuple):
    rank: str
    suit: str

    @property
    def value(self):
        """Hard value: an ace counts 1."""
        return min(RANKS.index(self.rank) + 1, 10)


class Deck:
    def __init__(self, rng: random.Random, stacked=()):
        self.cards = [Card(rank, suit) for suit in SUITS for rank in RANKS]
        rng.shuffle(self.cards)
        # Cards are dealt from the end, so the stacked ones go there in reverse.
        self.cards += reversed(stacked)

    def deal(self):
        return self.cards.pop()
