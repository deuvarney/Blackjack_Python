"""The stored chart against the written rules at
https://wizardofodds.com/games/blackjack/strategy/4-decks/ (stand on soft 17, with
double after split)."""

import pytest
from conftest import cards

from blackjack.hand import Hand
from blackjack.round import Action
from blackjack.strategy import advise, chart

UP = range(1, 11)  # An ace is 1.


def expected(total, soft, up):
    if not soft:
        if (total == 16 and up in (9, 10, 1)) or (total == 15 and up == 10):
            return "Rh"
        if (total == 9 and 3 <= up <= 6) or (total == 10 and up not in (10, 1)):
            return "D"
        if total == 11 and up != 1:
            return "D"
        stand = total >= 17 or (total >= 13 and 2 <= up <= 6) or (total == 12 and 4 <= up <= 6)
        return "S" if stand else "H"
    doubles = {13: (5, 6), 14: (5, 6), 15: (4, 5, 6), 16: (4, 5, 6), 17: (3, 4, 5, 6)}
    if up in doubles.get(total, ()):
        return "D"
    if total == 18 and up in (3, 4, 5, 6):
        return "Ds"
    if total >= 19 or (total == 18 and up not in (9, 10, 1)):
        return "S"
    return "H"


def hand_of(total, soft):
    if soft:
        return Hand(cards("A", str(total - 11)))
    first = min(total - 2, 10)
    ranks = [str(first), str(total - first)]
    if total > 20:
        ranks = ["10", "9", str(total - 19)]
    return Hand(cards(*ranks))


@pytest.mark.parametrize("up", UP)
def test_hard_totals(up):
    for total in range(5, 21):
        # A two-card hand of this total; which two cards doesn't matter to the chart.
        assert chart(hand_of(total, False), up, False) == expected(total, False, up), total


@pytest.mark.parametrize("up", UP)
def test_soft_totals(up):
    for total in range(13, 21):
        assert chart(hand_of(total, True), up, False) == expected(total, True, up), total


@pytest.mark.parametrize("up", UP)
def test_pairs(up):
    splits = {
        1: UP,
        2: range(2, 8),
        3: range(2, 8),
        4: (5, 6),
        5: (),
        6: range(2, 7),
        7: range(2, 8),
        8: UP,
        9: (2, 3, 4, 5, 6, 8, 9),
        10: (),
    }
    for value, against in splits.items():
        rank = "A" if value == 1 else str(value)
        code = chart(Hand(cards(rank, rank)), up, True)
        assert (code == "P") == (up in against), rank
        if code != "P":
            assert code == expected(value * 2, False, up), rank


def test_advice_falls_back_when_an_action_is_not_allowed(stacked_round):
    assert advise(stacked_round("5", "6", "6", "10")) is Action.DOUBLE
    assert advise(stacked_round("5", "6", "6", "10", balance=1000)) is Action.HIT
    assert advise(stacked_round("A", "4", "7", "10", balance=1000)) is Action.STAND
    assert advise(stacked_round("10", "10", "6", "7")) is Action.SURRENDER
    assert advise(stacked_round("8", "10", "8", "7", balance=1000)) is Action.SURRENDER
    assert advise(stacked_round("8", "10", "8", "7")) is Action.SPLIT


def test_never_insure(stacked_round):
    assert advise(stacked_round("10", "A", "9", "7")) is Action.DECLINE
