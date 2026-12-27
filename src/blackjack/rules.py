"""The table's rules, in one place. Money is in whole cents."""

from dataclasses import dataclass
from enum import Enum


class Action(Enum):
    HIT = "hit"
    STAND = "stand"
    DOUBLE = "double"
    SPLIT = "split"
    SURRENDER = "surrender"
    INSURE = "insure"
    DECLINE = "decline"


# Where computer players sit, by how many there are. Listed in the order they play:
# from the dealer's left (the right of the screen), with you in the middle.
SEATING = {
    0: (),
    1: ("left_in",),
    2: ("right_in", "left_in"),
    3: ("right_out", "right_in", "left_in"),
    4: ("right_out", "right_in", "left_in", "left_out"),
}


@dataclass(frozen=True)
class Rules:
    decks: int = 6
    penetration: float = 0.75  # Shuffle once this share of the shoe has been dealt.
    min_bet: int = 500
    max_bet: int = 50_000
    start_bankroll: int = 100_000
    chips: tuple = (500, 2_500, 10_000)
    max_hands: int = 4
    hit_soft_17: bool = False  # The dealer stands on all 17s, or hits a soft one.
    surrender: bool = True  # Late surrender, as the first decision.


RULES = Rules()


@dataclass(frozen=True)
class Stakes:
    """A table's limits. Higher ones open once the bankroll has reached unlock cents."""

    name: str
    min_bet: int
    max_bet: int
    chips: tuple
    unlock: int


# Bets stay multiples of $5, so 3:2 and halves stay exact. Behind the high_stakes flag.
STAKES = (
    Stakes("Low", 500, 50_000, (500, 2_500, 10_000), 0),
    Stakes("Mid", 2_500, 250_000, (2_500, 10_000, 50_000), 500_000),
    Stakes("High", 10_000, 1_000_000, (10_000, 50_000, 250_000), 2_500_000),
    Stakes("Private", 50_000, 5_000_000, (50_000, 250_000, 1_000_000), 10_000_000),
)
STAKES_BY_NAME = {stakes.name: stakes for stakes in STAKES}

# Fixed rules: the dealer checks for blackjack before the player acts. Doubling is allowed on any
# two cards, also after a split. Split aces get one card each. Surrender is the first decision
# only. Blackjack pays 3:2 and insurance 2:1. The rest are options (rule_options): see Table.


def dealer_line(rules):
    """What the felt says about the dealer."""
    return "Dealer hits soft 17" if rules.hit_soft_17 else "Dealer stands on all 17s"


def chip_label(cents):
    """A chip's value in few enough characters to sit on the chip: $5, $500, $2.5K, $10K."""
    if cents < 100_000:
        return money(cents)
    thousands = cents / 100_000
    return f"${thousands:g}K"


def money(cents):
    dollars, rest = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}${dollars:,}" + (f".{rest:02}" if rest else "")
