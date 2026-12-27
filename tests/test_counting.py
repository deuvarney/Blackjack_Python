from conftest import cards

from blackjack import counting
from blackjack.cards import Card


def test_hi_lo_values():
    assert [counting.value(Card.parse(r)) for r in ("2", "6", "7", "9", "10", "K", "A")] == [
        1,
        1,
        0,
        0,
        -1,
        -1,
        -1,
    ]


def test_the_running_count_adds_only_the_cards_that_can_be_seen(stacked_round):
    round_ = stacked_round("2", "K", "5", "3")
    everything = counting.running_count(10, round_)
    assert everything == 10 + 1 - 1 + 1 + 1
    hole = round_.dealer.cards[1]
    assert counting.running_count(10, round_, lambda card: card is not hole) == everything - 1
    assert counting.running_count(7, None) == 7


def test_the_true_count_divides_by_the_decks_left():
    assert counting.true_count(6, 104) == 3.0
    assert counting.true_count(-3, 78) == -2.0
    assert counting.true_count(5, 0) == 0.0


def test_signed():
    assert [counting.signed(n) for n in (3, 0, -2)] == ["+3", "0", "-2"]


def test_a_card_list_helper_is_available():
    assert len(cards("A", "K")) == 2
