from types import SimpleNamespace

from blackjack import speech
from blackjack.cards import Card


def table_with(round_=None, simple=False):
    return SimpleNamespace(round=round_, simple=simple, balance=95_000, bet=500)


def test_cards_are_named_in_words():
    assert speech.card_name(Card("A", "S")) == "ace of spades"
    assert speech.card_name(Card("10", "H")) == "10 of hearts"
    assert speech.card_name(Card("K", "D")) == "king of diamonds"


def test_between_hands_it_says_what_to_do():
    assert speech.describe(table_with()) == "Place your bet. Bankroll $950, bet $5."
    assert speech.describe(table_with(simple=True)) == "Press Deal to play."


def test_a_menu_says_how_to_use_it():
    words = speech.describe(table_with(), "rules")
    assert words.startswith("Rules open.") and "arrow keys" in words
    assert speech.describe(table_with(), True).startswith("Settings open.")


def test_a_hand_in_play_lists_only_what_can_be_seen_and_done(stacked_round):
    round_ = stacked_round("9", "8", "4", "K")
    words = speech.describe(table_with(round_))
    assert "Dealer shows 8 of spades." in words
    assert "king" not in words  # The hole card.
    assert "You have 9 of spades, 4 of spades, hard 13." in words
    assert "You can hit, stand, double, surrender." in words


def test_insurance_is_offered_in_words(stacked_round):
    round_ = stacked_round("9", "A", "4", "K")
    words = speech.describe(table_with(round_))
    assert "Insurance? Yes or no." in words and "You can insure, decline." in words


def test_a_finished_round_says_what_happened(stacked_round):
    from blackjack.round import Action

    round_ = stacked_round("10", "9", "5", "8", "K")
    round_.act(Action.HIT)  # 25: bust
    words = speech.describe(table_with(round_))
    assert "Dealer has 9 of spades, 8 of spades, hard 17." in words
    assert "You bust with 25." in words and "You lost $10." in words


def test_a_win_and_a_push_are_told_plainly(stacked_round):
    from blackjack.round import Action

    won = stacked_round("10", "9", "10", "8")
    won.act(Action.STAND)
    assert "You won $10." in speech.describe(table_with(won))
    push = stacked_round("10", "9", "7", "8")
    push.act(Action.STAND)
    assert "You got your bet back." in speech.describe(table_with(push))


def test_split_hands_are_numbered(stacked_round):
    from blackjack.round import Action

    round_ = stacked_round("8", "9", "8", "7", "3", "4")
    round_.act(Action.SPLIT)
    assert "Hand 1 of 2:" in speech.describe(table_with(round_))
