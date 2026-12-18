"""Cards and the shoe they are dealt from."""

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

    @classmethod
    def parse(cls, text):
        """Read "A", "10", "T", "KH" and the like. Without a suit, spades."""
        text = text.strip().upper()
        suit = "S"
        if len(text) > 1 and text[-1] in SUITS:
            text, suit = text[:-1], text[-1]
        rank = "10" if text == "T" else text
        if rank not in RANKS:
            raise ValueError(f"not a card: {text!r}")
        return cls(rank, suit)


class Shoe:
    def __init__(self, rng: random.Random, decks=6, penetration=0.75, stacked=()):
        self.rng = rng
        self.size = 52 * decks
        self.cut = self.size - int(self.size * penetration)  # Cards left behind the cut card.
        self.shuffle()
        for card in stacked:
            if card in self.cards:
                self.cards.remove(card)
        # Cards are dealt from the end, so the stacked ones go there in reverse.
        self.cards += [Card(*card) for card in reversed(stacked)]

    def shuffle(self):
        decks = self.size // 52
        self.cards = [Card(r, s) for _ in range(decks) for s in SUITS for r in RANKS]
        self.rng.shuffle(self.cards)

    @property
    def needs_shuffle(self):
        """Past the cut card. Only checked between rounds."""
        return len(self.cards) <= self.cut

    def deal(self):
        if not self.cards:
            self.shuffle()
        return self.cards.pop()
