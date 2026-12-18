"""Cards are stacked in deal order: player, dealer up card, player, dealer hole card, hits."""

from blackjack.round import Outcome


def test_only_one_ace_counts_as_eleven(stacked_round):
    game = stacked_round("A", "6", "AH", "10", "9", "2")
    game.hit()
    assert game.player.value == 21


def test_busting_loses_without_the_dealer_drawing(stacked_round):
    game = stacked_round("10", "9", "10", "5", "5")
    game.hit()
    assert game.outcome is Outcome.BUST
    assert len(game.dealer.cards) == 2


def test_dealer_draws_to_17_even_when_already_ahead(stacked_round):
    game = stacked_round("10", "6", "2", "7", "5")
    game.stand()
    assert game.dealer.value == 18


def test_dealer_draws_with_a_high_card_against_a_low_hand(stacked_round):
    game = stacked_round("2", "10", "2", "3", "5")
    game.stand()
    assert game.dealer.value == 18


def test_dealer_stands_on_soft_17(stacked_round):
    game = stacked_round("10", "A", "8", "6", "5")
    game.stand()
    assert game.dealer.value == 17
    assert game.outcome is Outcome.WIN


def test_a_natural_wins_at_once(stacked_round):
    game = stacked_round("A", "5", "K", "6", "10")
    assert game.outcome is Outcome.WIN
    assert len(game.dealer.cards) == 2


def test_a_dealer_natural_ends_the_round_before_the_player_acts(stacked_round):
    game = stacked_round("10", "A", "9", "K")
    assert game.outcome is Outcome.LOSS


def test_two_naturals_push(stacked_round):
    assert stacked_round("A", "AH", "K", "KH").outcome is Outcome.PUSH


def test_the_hole_card_is_hidden_during_the_players_turn(stacked_round):
    game = stacked_round("2", "9", "3", "8")
    assert game.dealer_showing == 9
    game.stand()
    assert game.dealer_showing == 17
