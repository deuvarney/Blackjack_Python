import random

from blackjack.cards import Card, Shoe
from blackjack.round import Action
from blackjack.rules import STAKES, chip_label
from blackjack.storage import MemoryStore
from blackjack.table import Table


def table(store=None, tables=True, stacked=()):
    shoe = Shoe(random.Random(1), stacked=[Card.parse(c) for c in stacked])
    return Table(shoe, store or MemoryStore(), tables=tables)


def rich(store=None, balance=3_000_000, **kwargs):
    store = store or MemoryStore()
    store.save({"balance": balance, "best": balance})
    return table(store, **kwargs)


def test_every_table_has_whole_five_dollar_chips_and_limits():
    for stakes in STAKES:
        assert stakes.min_bet % 500 == 0 and stakes.max_bet % 500 == 0
        assert all(chip % 500 == 0 for chip in stakes.chips)
        assert stakes.min_bet == stakes.chips[0]
    assert [s.unlock for s in STAKES] == sorted(s.unlock for s in STAKES)


def test_chips_are_labelled_short_enough_for_a_chip():
    assert [chip_label(c) for c in (500, 2_500, 10_000, 50_000, 250_000, 1_000_000)] == [
        "$5",
        "$25",
        "$100",
        "$500",
        "$2.5K",
        "$10K",
    ]


def test_with_the_flag_off_there_is_one_table_whatever_the_bankroll():
    game = rich(tables=False)
    assert game.stakes == "Low" and not game.unlocked("Mid")
    game.set_stakes("Mid")
    assert game.stakes == "Low" and game.rules.max_bet == 50_000


def test_a_new_player_sits_at_the_low_table_and_only_it_is_open():
    game = table()
    assert game.stakes == "Low"
    assert [s.name for s in STAKES if game.unlocked(s.name)] == ["Low"]
    game.set_stakes("Mid")
    assert game.stakes == "Low"


def test_a_table_opens_once_the_bankroll_has_reached_it():
    game = rich(balance=500_000)
    assert game.unlocked("Mid") and not game.unlocked("High")
    game.set_stakes("Mid")
    assert game.stakes == "Mid"
    assert (game.rules.min_bet, game.rules.max_bet) == (2_500, 250_000)
    assert game.bet == 2_500


def test_an_open_table_stays_open_after_the_bankroll_falls():
    store = MemoryStore()
    store.save({"balance": 90_000, "best": 3_000_000})
    game = table(store)
    assert game.unlocked("High") and game.stakes == "Low"
    game.set_stakes("Mid")
    assert game.stakes == "Mid"


def test_the_table_cannot_be_changed_during_a_hand():
    game = rich(stacked=["10", "9", "10", "8"])
    game.deal()
    game.set_stakes("Mid")
    assert game.stakes == "Low"
    game.act(Action.STAND)
    game.set_stakes("Mid")
    assert game.stakes == "Mid"


def test_the_table_cannot_be_changed_in_simple_mode():
    game = rich()
    game.set_mode("simple")
    game.set_stakes("Mid")
    assert game.stakes == "Low"


def test_a_table_the_bankroll_cannot_cover_is_not_taken():
    store = MemoryStore()
    store.save({"balance": 1_000, "best": 3_000_000})
    game = table(store)
    game.set_stakes("Private")
    assert game.stakes == "Low"


def test_the_chips_and_limits_follow_the_table():
    game = rich()
    game.set_stakes("High")
    assert game.rules.chips == (10_000, 50_000, 250_000)
    game.clear_bet()
    for _ in range(10):
        game.add_chip(250_000)
    assert game.bet == 1_000_000


def test_a_loss_that_leaves_the_bankroll_short_moves_down_a_table():
    store = MemoryStore()
    store.save({"balance": 1_000_000, "best": 3_000_000})
    game = table(store, stacked=["10", "6", "10", "9", "10"])
    game.set_stakes("High")
    game.clear_bet()
    for _ in range(4):
        game.add_chip(250_000)
    assert game.bet == 1_000_000
    game.deal()
    game.act(Action.HIT)  # 26: bust, and the whole bankroll goes.
    assert game.balance == 0 and game.stakes == "Low"


def test_the_table_and_the_best_bankroll_are_saved():
    store = MemoryStore()
    game = rich(store, balance=500_000)
    game.set_stakes("Mid")
    again = table(store)
    assert (again.stakes, again.best) == ("Mid", 500_000)


def test_resetting_the_bankroll_goes_back_to_the_low_table_but_keeps_the_tables_open():
    game = rich(balance=500_000)
    game.set_stakes("Mid")
    game.reset_bankroll()
    assert game.stakes == "Low" and game.balance == 100_000
    assert game.unlocked("Mid")


def test_a_saved_table_is_ignored_when_the_flag_is_off():
    store = MemoryStore()
    store.save({"balance": 500_000, "best": 500_000, "stakes": "Mid"})
    game = table(store, tables=False)
    assert game.stakes == "Low" and game.rules.max_bet == 50_000
