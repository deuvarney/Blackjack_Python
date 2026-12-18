"""The value of a hand."""


class Hand:
    def __init__(self, cards=()):
        self.cards = list(cards)

    def add(self, card):
        self.cards.append(card)

    @property
    def natural(self):
        """An ace and a ten as the first two cards."""
        return len(self.cards) == 2 and self.value == 21

    @property
    def value(self):
        """Aces count 1; one of them counts 11 if that doesn't bust."""
        value = sum(card.value for card in self.cards)
        if any(card.rank == "A" for card in self.cards) and value + 10 <= 21:
            value += 10
        return value
