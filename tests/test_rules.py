"""Cards are stacked in deal order: player, dealer up card, player, dealer hole card, hits."""

from dataclasses import replace

import pytest

from blackjack.round import Action, Phase, Result, explain
from blackjack.rules import RULES


def results(round_):
    return [hand.result for hand in round_.hands]


def test_only_one_ace_counts_as_eleven(stacked_round):
    game = stacked_round("A", "6", "AH", "10", "9", "2")
    game.act(Action.HIT)
    assert game.hands[0].value == 21


def test_soft_and_hard_totals(stacked_round):
    game = stacked_round("A", "6", "6", "10", "9")
    assert game.hands[0].total == "soft 17"
    game.act(Action.HIT)
    assert game.hands[0].total == "hard 16"


def test_busting_loses_without_the_dealer_drawing(stacked_round):
    game = stacked_round("10", "9", "10", "5", "5")
    game.act(Action.HIT)
    assert results(game) == [Result.BUST]
    assert len(game.dealer.cards) == 2
    assert game.wallet.balance == 99_000


def test_dealer_draws_to_17_even_when_already_ahead(stacked_round):
    game = stacked_round("10", "6", "2", "7", "5")
    game.act(Action.STAND)
    assert game.dealer.value == 18


def test_dealer_draws_with_a_high_card_against_a_low_hand(stacked_round):
    game = stacked_round("2", "10", "2", "3", "5")
    game.act(Action.STAND)
    assert game.dealer.value == 18


def test_dealer_stands_on_soft_17(stacked_round):
    game = stacked_round("10", "A", "8", "6", "5")
    game.act(Action.DECLINE)
    game.act(Action.STAND)
    assert game.dealer.value == 17
    assert results(game) == [Result.WIN]


def test_a_natural_pays_3_to_2_at_once(stacked_round):
    game = stacked_round("A", "5", "K", "6", "10", bet=500)
    assert results(game) == [Result.BLACKJACK]
    assert game.net == 750
    assert game.wallet.balance == 100_750
    assert len(game.dealer.cards) == 2


def test_a_dealer_natural_ends_the_round_before_the_player_acts(stacked_round):
    game = stacked_round("10", "K", "9", "A")
    assert results(game) == [Result.DEALER_BLACKJACK]
    assert game.actions() == set()
    assert game.net == -1000


def test_two_naturals_push(stacked_round):
    game = stacked_round("A", "K", "K", "AH")
    assert results(game) == [Result.PUSH]
    assert game.net == 0


def test_a_push_returns_the_bet(stacked_round):
    game = stacked_round("10", "10", "8", "8")
    game.act(Action.STAND)
    assert results(game) == [Result.PUSH]
    assert game.wallet.balance == 100_000


def test_the_hole_card_is_hidden_during_the_players_turn(stacked_round):
    game = stacked_round("2", "9", "3", "8")
    assert game.dealer_showing.value == 9
    game.act(Action.STAND)
    assert game.dealer_showing.value == 17


def test_double_takes_one_card_and_pays_on_twice_the_bet(stacked_round):
    game = stacked_round("5", "6", "6", "10", "9", "10")
    assert game.act(Action.DOUBLE)
    assert game.over
    assert len(game.hands[0].cards) == 3
    assert game.hands[0].bet == 2000
    assert game.net == 2000


def test_no_double_or_split_without_the_money(stacked_round):
    game = stacked_round("8", "6", "8H", "10", balance=1000)
    assert game.actions() == {Action.HIT, Action.STAND, Action.SURRENDER}
    assert not game.act(Action.DOUBLE)
    assert game.wallet.balance == 0


def test_double_and_surrender_are_first_decisions_only(stacked_round):
    game = stacked_round("2", "6", "3", "10", "4")
    game.act(Action.HIT)
    assert game.actions() == {Action.HIT, Action.STAND}


def test_split_plays_both_hands(stacked_round):
    # 8 8 against 6: first hand gets 3 and doubles to 21, second gets 10 and stands.
    game = stacked_round("8", "6", "8H", "10", "3", "10", "10", "9")
    assert game.act(Action.SPLIT)
    assert game.hands[0].total == "hard 11"
    assert Action.SURRENDER not in game.actions()
    game.act(Action.DOUBLE)
    assert game.active == 1
    game.act(Action.STAND)
    assert [hand.value for hand in game.hands] == [21, 18]
    assert game.staked == 3000
    assert game.dealer.value == 25
    assert game.net == 3000


def test_split_aces_get_one_card_each_and_21_is_not_a_natural(stacked_round):
    game = stacked_round("A", "6", "AH", "10", "K", "5", "10")
    game.act(Action.SPLIT)
    assert game.over
    assert [len(hand.cards) for hand in game.hands] == [2, 2]
    assert game.hands[0].total == "soft 21"
    assert results(game) == [Result.DEALER_BUST, Result.DEALER_BUST]
    assert game.net == 2000


def test_only_equal_ranks_split(stacked_round):
    assert Action.SPLIT not in stacked_round("10", "6", "K", "7").actions()


def test_no_more_than_four_hands(stacked_round):
    game = stacked_round("8", "6", "8", "10", "8", "8", "8", "8")
    for _ in range(3):
        assert game.act(Action.SPLIT)
    assert len(game.hands) == 4
    assert Action.SPLIT not in game.actions()


def test_surrender_returns_half(stacked_round):
    game = stacked_round("10", "10", "6", "7", bet=500)
    game.act(Action.SURRENDER)
    assert results(game) == [Result.SURRENDER]
    assert game.net == -250
    assert len(game.dealer.cards) == 2


@pytest.mark.parametrize(("hole", "net"), [("K", 0), ("7", -1500)])
def test_insurance_costs_half_and_pays_2_to_1(stacked_round, hole, net):
    game = stacked_round("10", "A", "8", hole)
    assert game.phase is Phase.INSURANCE
    assert game.act(Action.INSURE)
    if not game.over:
        game.act(Action.STAND)  # 18 against the dealer's soft 18.
        net = -500
    assert game.net == net


def test_insurance_is_not_offered_if_it_cannot_be_paid_for(stacked_round):
    assert stacked_round("10", "A", "8", "7", balance=1000).phase is Phase.PLAYER


def test_every_result_has_a_reason(stacked_round):
    game = stacked_round("10", "9", "10", "8")
    game.act(Action.STAND)
    assert explain(game.hands[0], game.dealer) == "Your 20 beats 17"


def test_a_dealer_who_hits_soft_17_draws_again(stacked_round):
    rules = replace(RULES, hit_soft_17=True)
    game = stacked_round("10", "A", "8", "6", "5", rules=rules)  # Soft 17, then a 5: soft 12.
    game.act(Action.DECLINE)
    game.act(Action.STAND)
    assert game.dealer.cards[2].rank == "5"  # It drew, where a standing dealer would not.
    assert game.dealer.value >= 17 and not (game.dealer.value == 17 and game.dealer.soft)


def test_a_dealer_who_hits_soft_17_stands_on_hard_17_and_soft_18(stacked_round):
    rules = replace(RULES, hit_soft_17=True)
    hard = stacked_round("10", "10", "8", "7", "9", rules=rules)
    hard.act(Action.STAND)
    assert hard.dealer.value == 17 and len(hard.dealer.cards) == 2
    soft = stacked_round("10", "A", "9", "7", "9", rules=rules)  # Soft 18.
    soft.act(Action.DECLINE)
    soft.act(Action.STAND)
    assert soft.dealer.value == 18 and len(soft.dealer.cards) == 2


def test_surrender_can_be_taken_away(stacked_round):
    rules = replace(RULES, surrender=False)
    game = stacked_round("10", "10", "6", "7", rules=rules)
    assert Action.SURRENDER not in game.actions()
    assert Action.SURRENDER in stacked_round("10", "10", "6", "7").actions()
