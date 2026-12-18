"""One round of play."""

from enum import Enum

from .hand import Hand


class Outcome(Enum):
    BUST = "You've busted"
    WIN = "Player Wins :)"
    LOSS = "Computer Wins :("
    PUSH = "Draw"


class Round:
    def __init__(self, deck):
        self.deck = deck
        self.player = Hand()
        self.dealer = Hand()
        self.outcome = None
        for _ in range(2):
            self.player.add(deck.deal())
            self.dealer.add(deck.deal())
        # A natural on either side ends the round before anyone acts.
        if self.player.natural or self.dealer.natural:
            self._settle()

    @property
    def in_play(self):
        return self.outcome is None

    @property
    def dealer_showing(self):
        """The dealer's total as far as the player can see it."""
        if self.in_play:
            return Hand(self.dealer.cards[:1]).value
        return self.dealer.value

    def hit(self):
        if not self.in_play:
            return
        self.player.add(self.deck.deal())
        if self.player.value > 21:
            self.outcome = Outcome.BUST
        elif self.player.value == 21:
            self.stand()

    def stand(self):
        if not self.in_play:
            return
        while self.dealer.value < 17:
            self.dealer.add(self.deck.deal())
        self._settle()

    def _settle(self):
        player, dealer = self.player, self.dealer
        if player.natural or dealer.natural:
            if player.natural and dealer.natural:
                self.outcome = Outcome.PUSH
            else:
                self.outcome = Outcome.WIN if player.natural else Outcome.LOSS
        elif dealer.value > 21 or dealer.value < player.value:
            self.outcome = Outcome.WIN
        elif dealer.value > player.value:
            self.outcome = Outcome.LOSS
        else:
            self.outcome = Outcome.PUSH
