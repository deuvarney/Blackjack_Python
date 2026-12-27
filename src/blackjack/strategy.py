"""Basic strategy for this table: 4 to 8 decks, double after split, late surrender, and a dealer
who stands on all 17s or, as an option, hits soft 17 (see HITS_SOFT_17).

Source: the 4-8 deck chart at https://en.wikipedia.org/wiki/Blackjack#Basic_strategy, which
is for a dealer who hits soft 17, with its six listed changes for one who stands (hit 11
and 15 against an ace; stand on 17 against an ace, soft 18 against a 2 and soft 19 against
a 6; split eights against an ace). tests/test_strategy.py checks every cell against the
written stand-on-17 rules at https://wizardofodds.com/games/blackjack/strategy/4-decks/.

Columns are the dealer's up card: 2 3 4 5 6 7 8 9 10 A.
H hit, S stand, D double or else hit, Ds double or else stand, P split,
Rh surrender or else hit.
"""

from .rules import Action

HARD = {  # Totals of 8 or less hit; 18 or more stand.
    9: "H D D D D H H H H H",
    10: "D D D D D D D D H H",
    11: "D D D D D D D D D H",
    12: "H H S S S H H H H H",
    13: "S S S S S H H H H H",
    14: "S S S S S H H H H H",
    15: "S S S S S H H H Rh H",
    16: "S S S S S H H Rh Rh Rh",
    17: "S S S S S S S S S S",
}
SOFT = {  # Soft 12 is a pair of aces that can't be split.
    12: "H H H H D H H H H H",
    13: "H H H D D H H H H H",
    14: "H H H D D H H H H H",
    15: "H H D D D H H H H H",
    16: "H H D D D H H H H H",
    17: "H D D D D H H H H H",
    18: "S Ds Ds Ds Ds S S H H H",
    19: "S S S S S S S S S S",
    20: "S S S S S S S S S S",
}
PAIRS = {  # By card value; an ace is 1.
    1: "P P P P P P P P P P",
    2: "P P P P P P H H H H",
    3: "P P P P P P H H H H",
    4: "H H H P P H H H H H",
    5: "D D D D D D D D H H",
    6: "P P P P P H H H H H",
    7: "P P P P P P H H H H",
    8: "P P P P P P P P P P",
    9: "P P P P P S P P S S",
    10: "S S S S S S S S S S",
}


# Where the chart differs for a dealer who hits soft 17: the same six cells the module's source
# lists, in the other direction. Rs is surrender else stand, Rp surrender else split.
HITS_SOFT_17 = {
    ("hard", 11, 1): "D",
    ("hard", 15, 1): "Rh",
    ("hard", 17, 1): "Rs",
    ("soft", 18, 2): "Ds",
    ("soft", 19, 6): "Ds",
    ("pair", 8, 1): "Rp",
}


def chart(hand, up_value, can_split, hits_soft_17=False):
    """The chart's code for a hand against an up card worth up_value (an ace is 1)."""
    column = 9 if up_value == 1 else up_value - 2
    if can_split:
        kind, total, row = "pair", hand.cards[0].value, PAIRS[hand.cards[0].value]
    else:
        kind, total = ("soft" if hand.soft else "hard"), hand.value
        found = (SOFT if hand.soft else HARD).get(total)
        if found is None:
            return "S" if total >= 17 else "H"
        row = found
    if hits_soft_17 and (kind, total, up_value) in HITS_SOFT_17:
        return HITS_SOFT_17[kind, total, up_value]
    return row.split()[column]


def advise(round_):
    """The action basic strategy takes now, from those the round allows."""
    allowed = round_.actions()
    if Action.DECLINE in allowed:
        return Action.DECLINE  # Basic strategy never takes insurance.
    hits = round_.rules.hit_soft_17
    code = chart(round_.hand, round_.dealer.cards[0].value, Action.SPLIT in allowed, hits)
    if code in ("Rs", "Rp"):  # Surrender if it is allowed, else the plain play.
        if Action.SURRENDER in allowed:
            return Action.SURRENDER
        code = "S" if code == "Rs" else "P"
    if code == "P":
        return Action.SPLIT
    if code in ("D", "Ds") and Action.DOUBLE in allowed:
        return Action.DOUBLE
    if code == "Rh" and Action.SURRENDER in allowed:
        return Action.SURRENDER
    return Action.STAND if code in ("S", "Ds") else Action.HIT
