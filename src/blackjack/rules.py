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


RULES = Rules()

# Fixed rules, printed on the felt. The dealer stands on all 17s and checks for
# blackjack before the player acts. Doubling is allowed on any two cards, also
# after a split. Split aces get one card each. Surrender is the first decision only.
FELT = "Blackjack pays 3:2  ·  Dealer stands on all 17s  ·  Insurance pays 2:1"


def money(cents):
    dollars, rest = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}${dollars:,}" + (f".{rest:02}" if rest else "")
