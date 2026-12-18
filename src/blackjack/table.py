"""What lasts across rounds: the shoe, the bankroll and the bet."""

from .round import Round
from .rules import RULES


class Table:
    def __init__(self, shoe, store, rules=RULES):
        self.shoe, self.store, self.rules = shoe, store, rules
        saved = store.load()
        self.balance = self._amount(saved.get("balance"), rules.start_bankroll)
        self.bet = self._amount(saved.get("bet"), rules.min_bet)
        self.coach = saved.get("coach") is True
        self.round = None
        self.shuffled = False  # Whether the last deal started with a shuffle.
        self._fit_bet()

    @staticmethod
    def _amount(value, default):
        # Every payout is a multiple of 250 cents, so anything else is damage.
        if type(value) is int and value >= 0 and value % 250 == 0:
            return value
        return default

    @property
    def betting(self):
        return self.round is None or self.round.over

    @property
    def broke(self):
        return self.betting and self.balance < self.rules.min_bet

    def _fit_bet(self):
        """Keep the bet, or fall back to the minimum if it is no longer covered."""
        low, high = self.rules.min_bet, min(self.balance, self.rules.max_bet)
        if self.bet % low or self.bet > high:
            self.bet = low if low <= self.balance else 0

    def add_chip(self, chip):
        if self.betting and self.bet + chip <= min(self.balance, self.rules.max_bet):
            self.bet += chip
            return True
        return False

    def clear_bet(self):
        if self.betting:
            self.bet = 0

    def can_deal(self):
        return self.betting and self.rules.min_bet <= self.bet <= self.balance

    def deal(self):
        if not self.can_deal():
            return False
        self.shuffled = self.shoe.needs_shuffle
        if self.shuffled:
            self.shoe.shuffle()
        self.round = Round(self.shoe, self.bet, self, self.rules)
        self._after_move()
        return True

    def act(self, action):
        if self.round is None or not self.round.act(action):
            return False
        self._after_move()
        return True

    def start_over(self):
        if self.broke:
            self.balance = self.rules.start_bankroll
            self.bet = self.rules.min_bet
            self.round = None
            self.save()

    def _after_move(self):
        if self.round.over:
            self._fit_bet()
        # Saved after every move, so leaving mid-hand can't take a bet back.
        self.save()

    def save(self):
        self.store.save({"balance": self.balance, "bet": self.bet, "coach": self.coach})
