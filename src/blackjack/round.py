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
        self.player.add(deck.deal())
        self.dealer.add(deck.deal())
        self.player.add(deck.deal())
        if self.player.value == 21:
            self.stand()

    @property
    def in_play(self):
        return self.outcome is None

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
        # The dealer stops as soon as it is ahead (issue #10).
        if self.dealer.value <= min(self.player.value, 17):
            while self.dealer.value <= self.player.value:
                if self.dealer.value < 17:
                    self.dealer.add(self.deck.deal())
                if self.dealer.value >= 17:
                    break
        if self.dealer.value > 21 or self.dealer.value < self.player.value:
            self.outcome = Outcome.WIN
        elif self.dealer.value > self.player.value:
            self.outcome = Outcome.LOSS
        else:
            self.outcome = Outcome.PUSH
