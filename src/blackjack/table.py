"""What lasts across rounds: the mode, the shoe, the bankroll and the bet."""

from types import SimpleNamespace

from .round import Result, Round
from .rules import RULES
from .stats import Stats
from .themes import THEMES

MODES = ("simple", "betting")
# Settings a player can change, the values each allows, and what a new player gets.
CHOICES = {
    "coach": (False, True),
    "sound": (True, False),
    "bots": (0, 1, 2, 3, 4),
    "speed": ("slow", "normal", "fast"),
    "theme": tuple(THEMES),
    "lights": (True, False),
    "motion": ("full", "reduced"),
}
DEFAULTS = {
    "coach": False,
    "sound": True,
    "bots": 2,
    "speed": "normal",
    "theme": "neon",
    "lights": True,
    "motion": "full",
}


class Table:
    # The settings in CHOICES, set from the save file in __init__.
    coach: bool
    sound: bool
    bots: int
    speed: str
    theme: str
    lights: bool
    motion: str
    round: Round | None

    def __init__(self, shoe, store, rules=RULES):
        self.shoe, self.store, self.rules = shoe, store, rules
        saved = store.load()
        self.balance = self._amount(saved.get("balance"), rules.start_bankroll)
        self.bet = self._amount(saved.get("bet"), rules.min_bet)
        for name, allowed in CHOICES.items():
            value = saved.get(name)
            valid = type(value) is type(allowed[0]) and value in allowed
            setattr(self, name, value if valid else DEFAULTS[name])
        self.mode = saved.get("mode") if saved.get("mode") in MODES else "betting"
        self.simple_stats = Stats.from_dict(saved.get("simple_stats"))  # Simple mode's record.
        self.round = None
        self.shuffled = False  # Whether the last deal started with a shuffle.
        self.shuffled_from = 0  # Cards that were left in the shoe when it was shuffled.
        self.stats = Stats.from_dict(saved.get("stats"))
        self._counted: Round | None = None  # The last round added to the record.
        self._fit_bet()

    @staticmethod
    def _amount(value, default):
        # Every payout is a multiple of 250 cents, so anything else is damage.
        if type(value) is int and value >= 0 and value % 250 == 0:
            return value
        return default

    @property
    def score(self):
        """Simple mode's record as wins, losses and pushes."""
        stats = self.simple_stats
        return {"win": stats.wins, "loss": stats.losses, "push": stats.pushes}

    @property
    def record(self):
        """The record of the mode being played."""
        return self.simple_stats if self.simple else self.stats

    def clear_record(self):
        """Forget the record of the mode being played. The bankroll is not touched."""
        if self.simple:
            self.simple_stats = Stats()
        else:
            self.stats = Stats()
        self.save()

    @property
    def light_show(self):
        """The lights, dust and confetti: on unless they or all motion are switched off."""
        return self.lights and self.motion == "full"

    @property
    def calm(self):
        return self.motion == "reduced"

    @property
    def simple(self):
        return self.mode == "simple"

    @property
    def between_hands(self):
        return self.round is None or self.round.over

    @property
    def broke(self):
        return not self.simple and self.between_hands and self.balance < self.rules.min_bet

    def set_mode(self, mode):
        """Switch between simple play and betting. Only between hands."""
        if mode in MODES and mode != self.mode and self.between_hands:
            self.mode, self.round, self.shuffled = mode, None, False
            self.save()

    def configure(self, name, value):
        """Change a setting. A change of seats applies from the next deal."""
        if value not in CHOICES[name]:
            return
        setattr(self, name, value)
        if name == "bots" and self.between_hands:
            self.round = None
        self.save()

    def reset_bankroll(self):
        if self.between_hands:
            self._restart()

    def _restart(self):
        self.balance = self.rules.start_bankroll
        self.bet = self.rules.min_bet
        self.round = None
        if self.stats.hands:  # The chart shows the jump back up.
            self.stats.note_balance(self.balance)
        self.save()

    def _fit_bet(self):
        """Keep the bet, or fall back to the minimum if it is no longer covered."""
        low, high = self.rules.min_bet, min(self.balance, self.rules.max_bet)
        if self.bet % low or self.bet > high:
            self.bet = low if low <= self.balance else 0

    def _can_change_bet(self):
        return self.between_hands and not self.simple

    def add_chip(self, chip):
        if self._can_change_bet() and self.bet + chip <= min(self.balance, self.rules.max_bet):
            self.bet += chip
            return True
        return False

    def remove_chip(self, chip):
        if self._can_change_bet() and self.bet >= chip:
            self.bet -= chip
            return True
        return False

    def clear_bet(self):
        if self._can_change_bet():
            self.bet = 0

    def can_deal(self):
        if not self.between_hands:
            return False
        return self.simple or self.rules.min_bet <= self.bet <= self.balance

    def deal(self):
        if not self.can_deal():
            return False
        self.shuffled = self.shoe.needs_shuffle
        if self.shuffled:
            self.shuffled_from = len(self.shoe.cards)
            self.shoe.shuffle()
        if self.simple:
            nothing = SimpleNamespace(balance=0)
            self.round = Round(self.shoe, 0, nothing, self.rules, True, self.bots)
        else:
            self.round = Round(self.shoe, self.bet, self, self.rules, False, self.bots)
        self._after_move(self.round)
        return True

    def act(self, action):
        if self.round is None or not self.round.act(action):
            return False
        self._after_move(self.round)
        return True

    def start_over(self):
        if self.broke:
            self.balance = self.rules.start_bankroll
            self.bet = self.rules.min_bet
            self.round = None
            self.save()

    def _after_move(self, round_):
        if round_.over:
            if round_.simple:
                natural = round_.hands[0].natural
                step = {"win": 1, "loss": -1, "push": 0}[round_.outcome]
                self.simple_stats.record(step, natural)
            else:
                if self._counted is not round_:
                    self._counted = round_
                    natural = any(hand.result is Result.BLACKJACK for hand in round_.hands)
                    self.stats.record(round_.net, natural, self.balance)
                self._fit_bet()
        # Saved after every move, so leaving mid-hand can't take a bet back.
        self.save()

    def save(self):
        data = {
            "balance": self.balance,
            "bet": self.bet,
            "mode": self.mode,
            "stats": self.stats.to_dict(),
            "simple_stats": self.simple_stats.to_dict(),
        }
        data.update({name: getattr(self, name) for name in CHOICES})
        self.store.save(data)
