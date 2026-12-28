"""What lasts across rounds: the mode, the shoe, the bankroll and the bet."""

from dataclasses import replace
from datetime import date
from types import SimpleNamespace

from . import counting, daily
from .cards import Shoe
from .flags import Flags
from .round import Result, Round
from .rules import RULES, STAKES, STAKES_BY_NAME
from .stats import Stats
from .themes import THEMES

MODES = ("simple", "betting")
# Settings a player can change, the values each allows, and what a new player gets.
CHOICES = {
    "coach": (False, True),
    "sound": ("off", "low", "medium", "high"),
    "bots": (0, 1, 2, 3, 4),
    "speed": ("slow", "normal", "fast"),
    "theme": tuple(THEMES),
    "lights": (True, False),
    "motion": ("full", "reduced"),
    "stakes": tuple(stakes.name for stakes in STAKES),
    "decks": (1, 2, 4, 6, 8),
    "soft17": ("stand", "hit"),
    "surrender": (True, False),
    "count": ("off", "show", "practice"),
}
DEFAULTS = {
    "coach": False,
    "sound": "high",
    "bots": 2,
    "speed": "normal",
    "theme": "neon",
    "lights": True,
    "motion": "full",
    "stakes": "Low",
    "decks": 6,
    "soft17": "stand",
    "surrender": True,
    "count": "off",
}


class Table:
    # The settings in CHOICES, set from the save file in __init__.
    coach: bool
    sound: str
    bots: int
    speed: str
    theme: str
    lights: bool
    motion: str
    stakes: str
    decks: int
    soft17: str
    surrender: bool
    count: str
    round: Round | None

    def __init__(self, shoe, store, rules=RULES, tables=False, flags=None, today=date.today):
        """tables switches on the higher-stakes tables (the high_stakes flag). flags is what the
        Features screen shows and changes. today says what day it is, for the daily challenge."""
        self.flags = flags or Flags()
        self.today = today
        self.daily: daily.Daily | None = None  # The challenge being played, if any.
        self.shoe, self.store, self.rules, self.base_rules = shoe, store, rules, rules
        self.tables = tables
        saved = store.load()
        if type(saved.get("sound")) is bool:  # Sound was On or Off before it had levels.
            saved = {**saved, "sound": "high" if saved["sound"] else "off"}
        self.daily_scores = daily.clean(saved.get("daily_scores"))  # ISO date -> final bankroll.
        self.balance = self._amount(saved.get("balance"), rules.start_bankroll)
        self.bet = self._amount(saved.get("bet"), rules.min_bet)
        for name, allowed in CHOICES.items():
            value = saved.get(name)
            valid = type(value) is type(allowed[0]) and value in allowed
            setattr(self, name, value if valid else DEFAULTS[name])
        self.best = max(self._amount(saved.get("best"), 0), self.balance)  # Opens the tables.
        self.mode = saved.get("mode") if saved.get("mode") in MODES else "betting"
        self.simple_stats = Stats.from_dict(saved.get("simple_stats"))  # Simple mode's record.
        chosen = saved.get("flags")
        self.chosen_flags = (  # The features the player switched in Settings.
            {name: value for name, value in chosen.items() if isinstance(value, bool)}
            if isinstance(chosen, dict)
            else {}
        )
        self.help_seen = saved.get("help_seen") is True  # Opened the how-to-play once.
        self.count_base = 0  # The Hi-Lo count of the rounds since the last shuffle.
        self.count_guess = 0  # The player's own count, in practice.
        self.count_checks = self._amount_of(saved.get("count_checks"))
        self.count_right = min(self._amount_of(saved.get("count_right")), self.count_checks)
        self.last_check = None  # (guess, actual) of the last check, until something changes.
        self.round = None
        self.shuffled = False  # Whether the last deal started with a shuffle.
        self.shuffled_from = 0  # Cards that were left in the shoe when it was shuffled.
        self.stats = Stats.from_dict(saved.get("stats"))
        self._counted: Round | None = None  # The last round added to the record.
        self.set_rules()
        self._seat_at_stakes(self.stakes)
        self._fit_bet()

    @staticmethod
    def _amount_of(value):
        return value if type(value) is int and value >= 0 else 0

    # The daily challenge: the player's own table is put aside and comes back afterwards.

    def start_daily(self):
        """Begin today's challenge, between hands: a fresh bankroll, the standard rules and no
        computer players, on the day's shoe."""
        if not self.flags["daily_challenge"] or self.daily or not self.between_hands:
            return False
        day = self.today()
        own = {
            name: getattr(self, name)
            for name in (
                "balance",
                "bet",
                "mode",
                "bots",
                "stakes",
                "shoe",
                "rules",
                "base_rules",
                "count_base",
                "count_guess",
            )
        }
        self.daily = daily.Daily(day, day.isoformat() not in self.daily_scores, own)
        self.mode, self.bots, self.round, self.shuffled = "betting", 0, None, False
        self.balance, self.base_rules = daily.BANKROLL, RULES
        self.shoe = Shoe(daily.shoe_rng(day), RULES.decks, RULES.penetration)
        self.count_base = self.count_guess = 0
        self.last_check = None
        self._seat_at_stakes("Low")
        self.bet = self.rules.min_bet
        return True

    def leave_daily(self):
        """Back to the player's own table, whether or not the challenge was finished."""
        if self.daily is None or not self.between_hands:
            return False
        for name, value in self.daily.own.items():
            setattr(self, name, value)
        self.daily, self.round, self.shuffled, self.last_check = None, None, False, None
        self.save()
        return True

    def _daily_hand_done(self):
        run = self.daily
        if run is None:
            return
        run.hands += 1
        if run.hands >= daily.HANDS or self.balance < self.rules.min_bet:
            run.finished, run.final = True, self.balance
            if run.first:
                self.daily_scores = daily.clean(
                    {**self.daily_scores, run.day.isoformat(): run.final}
                )
            self.save()

    @property
    def counting(self):
        """Whether the count is on the screen at all, in either way."""
        return self.flags["counting_practice"] and self.count != "off"

    def _retire_round(self):
        """Put the round away. Its cards have left the shoe, so they stay in the count."""
        if self.round is not None:
            self.count_base += sum(counting.value(card) for card in self.round.dealt)
        self.round = None

    def adjust_count(self, step):
        """The player's own count, in practice."""
        self.count_guess += step
        self.last_check = None

    def check_count(self, actual):
        """Compare the player's count with the real one, and keep the score."""
        self.count_checks += 1
        self.count_right += self.count_guess == actual
        self.last_check = (self.count_guess, actual)
        self.save()
        return self.count_guess == actual

    @staticmethod
    def _amount(value, default):
        # Every payout is a multiple of 250 cents, so anything else is damage.
        if type(value) is int and value >= 0 and value % 250 == 0:
            return value
        return default

    def set_rules(self):
        """The rule options (rule_options) into the rules the table plays by, and a shoe of the
        decks chosen. Without the feature, the standard rules."""
        on = self.flags["rule_options"]
        self.base_rules = replace(
            self.base_rules,
            decks=self.decks if on else RULES.decks,
            hit_soft_17=on and self.soft17 == "hit",
            surrender=self.surrender if on else RULES.surrender,
        )
        if self.shoe.size != 52 * self.base_rules.decks:
            self.shoe = Shoe(self.shoe.rng, self.base_rules.decks, self.base_rules.penetration)
            self.count_base = self.count_guess = 0

    def unlocked(self, name):
        """Whether the table is open: the lowest always, the others once the bankroll has been
        high enough, and only with the higher-stakes tables switched on."""
        if name == STAKES[0].name:
            return True
        return self.tables and self.best >= STAKES_BY_NAME[name].unlock

    def _seat_at_stakes(self, name):
        """Sit at the named table, or the highest one the player has open and can afford."""
        order = [stakes.name for stakes in STAKES]
        index = order.index(name) if name in order else 0
        while index > 0 and (
            not self.unlocked(order[index]) or self.balance < STAKES_BY_NAME[order[index]].min_bet
        ):
            index -= 1
        self.stakes = order[index]
        chosen = STAKES_BY_NAME[self.stakes]
        self.rules = replace(
            self.base_rules,
            min_bet=chosen.min_bet,
            max_bet=chosen.max_bet,
            chips=chosen.chips,
        )
        if not self.tables:
            self.rules = self.base_rules

    def saw_help(self):
        if not self.help_seen:
            self.help_seen = True
            self.save()

    def refresh_stakes(self):
        """The tables or the rule options were switched on or off: sit at a table that is open."""
        if self.daily:
            return  # The challenge has its own table; the player's is looked at again afterwards.
        self.set_rules()
        self._seat_at_stakes(self.stakes)
        self._fit_bet()

    def set_stakes(self, name):
        """Move to another table, between hands, if it is open and the bankroll covers a bet."""
        if (
            name in STAKES_BY_NAME
            and name != self.stakes
            and self.between_hands
            and not self.simple
            and not self.daily
            and self.unlocked(name)
            and self.balance >= STAKES_BY_NAME[name].min_bet
        ):
            self._seat_at_stakes(name)
            self.bet = self.rules.min_bet
            self._retire_round()
            self.save()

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
    def save_problem(self):
        """Why progress is not being kept, or None."""
        return self.store.problem

    @property
    def simple(self):
        return self.mode == "simple"

    @property
    def between_hands(self):
        return self.round is None or self.round.over

    @property
    def broke(self):
        if self.simple or self.daily:  # The challenge ends when the money does.
            return False
        return self.between_hands and self.balance < self.rules.min_bet

    def set_mode(self, mode):
        """Switch between simple play and betting. Only between hands."""
        if mode in MODES and mode != self.mode and self.between_hands and not self.daily:
            self.mode, self.round, self.shuffled = mode, None, False
            self.save()

    def configure(self, name, value):
        """Change a setting. A change of seats applies from the next deal."""
        if value not in CHOICES[name]:
            return
        if name == "stakes":
            return self.set_stakes(value)
        if self.daily and name in ("bots", "decks", "soft17", "surrender"):
            return  # The challenge is played the same way by everyone.
        if name in ("decks", "soft17", "surrender"):
            if not (self.between_hands and self.flags["rule_options"]):
                return  # Not in the middle of a hand, and only with the feature.
            self._retire_round()  # Before a new shoe starts the count again.
            setattr(self, name, value)
            self.set_rules()
            self._seat_at_stakes(self.stakes)
            self.save()
            return
        setattr(self, name, value)
        if name == "bots" and self.between_hands:
            self._retire_round()
        self.save()

    def reset_bankroll(self):
        if self.between_hands and not self.daily:
            self._restart()

    def _restart(self):
        self.balance = self.base_rules.start_bankroll
        self._seat_at_stakes("Low")
        self.bet = self.rules.min_bet
        self._retire_round()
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
        if not self.between_hands or (self.daily and self.daily.finished):
            return False
        return self.simple or self.rules.min_bet <= self.bet <= self.balance

    def deal(self):
        if not self.can_deal():
            return False
        self._retire_round()
        self.shuffled = self.shoe.needs_shuffle
        if self.shuffled:
            self.shuffled_from = len(self.shoe.cards)
            self.shoe.shuffle()
            self.count_base = self.count_guess = 0  # A new shoe starts again from nothing.
        self.last_check = None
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
            self._retire_round()
            self.save()

    def _after_move(self, round_):
        if round_.over and self.daily:
            if self._counted is not round_:
                self._counted = round_
                self._daily_hand_done()
            self._seat_at_stakes(self.stakes)
            self._fit_bet()
        elif round_.over:
            if round_.simple:
                natural = round_.hands[0].natural
                step = {"win": 1, "loss": -1, "push": 0}[round_.outcome]
                self.simple_stats.record(step, natural)
            else:
                if self._counted is not round_:
                    self._counted = round_
                    natural = any(hand.result is Result.BLACKJACK for hand in round_.hands)
                    self.stats.record(round_.net, natural, self.balance)
                self.best = max(self.best, self.balance)
                self._seat_at_stakes(self.stakes)  # Down a table if it is no longer covered.
                self._fit_bet()
        # Saved after every move, so leaving mid-hand can't take a bet back.
        self.save()

    def save(self):
        own = self.daily.own if self.daily else {}  # What is kept is the player's own table.
        data = {
            "balance": own.get("balance", self.balance),
            "bet": own.get("bet", self.bet),
            "mode": own.get("mode", self.mode),
            "best": self.best,
            "daily_scores": self.daily_scores,
            "stats": self.stats.to_dict(),
            "simple_stats": self.simple_stats.to_dict(),
            "flags": self.chosen_flags,
            "help_seen": self.help_seen,
            "count_checks": self.count_checks,
            "count_right": self.count_right,
        }
        data.update({name: getattr(self, name) for name in CHOICES})
        for name in ("bots", "stakes"):
            data[name] = own.get(name, data[name])
        self.store.save(data)
