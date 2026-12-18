"""A hand of cards and the bet on it."""


class Hand:
    def __init__(self, cards=(), bet=0, from_split=False):
        self.cards = list(cards)
        self.bet = bet
        self.from_split = from_split
        self.surrendered = False
        self.result = None

    def add(self, card):
        self.cards.append(card)

    @property
    def soft(self):
        """An ace is counting 11."""
        return (
            any(card.rank == "A" for card in self.cards)
            and sum(card.value for card in self.cards) <= 11
        )

    @property
    def value(self):
        """Aces count 1; one of them counts 11 if that doesn't bust."""
        return sum(card.value for card in self.cards) + (10 if self.soft else 0)

    @property
    def natural(self):
        """An ace and a ten as the first two cards. A split hand can't have one."""
        return len(self.cards) == 2 and self.value == 21 and not self.from_split

    @property
    def bust(self):
        return self.value > 21

    @property
    def total(self):
        """The total in words: "soft 17", "hard 12", "blackjack"."""
        if self.natural:
            return "blackjack"
        if self.bust:
            return f"bust, {self.value}"
        return f"{'soft' if self.soft else 'hard'} {self.value}"
