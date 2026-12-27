import json
import random

import pytest

from blackjack import table as table_module
from blackjack.cards import Card, Shoe
from blackjack.round import Action
from blackjack.storage import FileStore, MemoryStore
from blackjack.table import Table


def table(store=None, stacked=(), seed=1):
    shoe = Shoe(random.Random(seed), stacked=[Card.parse(c) for c in stacked])
    return Table(shoe, store or MemoryStore())


def test_a_new_player_starts_with_1000():
    new = table()
    assert (new.balance, new.bet) == (100_000, 500)


def test_chips_cannot_exceed_the_bankroll_or_the_table_limit():
    game = table()
    game.clear_bet()
    for _ in range(20):
        game.add_chip(10_000)
    assert game.bet == 50_000
    game.balance = 1000
    game.clear_bet()
    assert game.add_chip(500) and game.add_chip(500)
    assert not game.add_chip(500)


def test_the_bankroll_is_saved_between_sessions(tmp_path):
    store = FileStore(tmp_path / "save.json")
    game = table(store, stacked=["10", "9", "10", "8"])
    game.add_chip(2_500)
    game.deal()
    game.act(Action.STAND)
    again = table(store)
    assert (again.balance, again.bet) == (103_000, 3_000)


def test_leaving_mid_hand_does_not_return_the_bet(tmp_path):
    store = FileStore(tmp_path / "save.json")
    table(store, stacked=["10", "9", "6", "8"]).deal()
    assert table(store).balance == 99_500


@pytest.mark.parametrize(
    "text",
    ["", "{", "[1]", "\udcff", json.dumps({"balance": -5, "bet": "x"}), '{"balance": 1.5}'],
)
def test_damaged_save_data_is_ignored(tmp_path, text):
    path = tmp_path / "save.json"
    path.write_bytes(text.encode("utf-8", "surrogatepass"))
    assert table(FileStore(path)).balance == 100_000


def test_going_broke_offers_a_fresh_start():
    store = MemoryStore()
    store.save({"balance": 500})
    game = table(store, stacked=["10", "10", "6", "9"])
    game.deal()
    game.act(Action.STAND)
    assert game.broke
    assert not game.can_deal()
    game.start_over()
    assert (game.balance, game.bet, game.broke) == (100_000, 500, False)


def test_the_shoe_is_shuffled_between_rounds_only():
    game = table()
    del game.shoe.cards[game.shoe.cut + 1 :]
    game.deal()
    assert not game.shuffled
    while not game.round.over:
        game.act(Action.STAND) or game.act(Action.DECLINE)
    game.deal()
    assert game.shuffled
    assert len(game.shoe.cards) > 300


def test_thousands_of_random_rounds_keep_every_card_and_cent():
    choose = random.Random(7)
    game = table(seed=7)
    seen = set()
    for _ in range(4000):
        game.start_over()
        game.clear_bet()
        for _ in range(choose.randint(1, 6)):
            game.add_chip(choose.choice(game.rules.chips))
        if not game.can_deal():
            game.clear_bet()
            game.add_chip(500)
        before = game.balance
        assert game.deal()
        if game.shuffled:
            seen.clear()
        for _ in range(100):
            if game.round.over:
                break
            assert game.balance >= 0
            game.act(choose.choice(sorted(game.round.actions(), key=lambda a: a.value)))
        round_ = game.round
        assert round_.over
        assert game.balance == before + round_.net
        dealt = {id(card) for card in round_.dealt}
        assert len(dealt) == len(round_.dealt) and not dealt & seen
        seen |= dealt
        assert len(game.shoe.cards) == game.shoe.size - len(seen)


def test_simple_mode_has_no_money_and_only_hit_and_stand():
    game = table(stacked=["8", "A", "8", "9", "5"])
    game.set_mode("simple")
    assert game.deal()
    assert game.round.actions() == {Action.HIT, Action.STAND}  # No insurance or split either.
    game.act(Action.STAND)
    assert game.score == {"win": 0, "loss": 1, "push": 0}
    assert game.balance == 100_000
    assert not game.add_chip(500)


def test_simple_mode_counts_wins_and_pushes_and_never_goes_broke():
    store = MemoryStore()
    store.save({"balance": 0, "mode": "simple"})
    game = table(store, stacked=["A", "9", "K", "7", "10", "10", "8", "8"])
    assert not game.broke
    game.deal()
    game.deal()
    game.act(Action.STAND)
    assert game.score == {"win": 1, "loss": 0, "push": 1}


def test_the_mode_changes_between_hands_only_and_is_saved(tmp_path):
    store = FileStore(tmp_path / "save.json")
    game = table(store, stacked=["10", "9", "6", "8"])
    game.deal()
    game.set_mode("simple")
    assert game.mode == "betting"
    game.act(Action.STAND)
    game.set_mode("simple")
    assert (game.mode, game.round) == ("simple", None)
    assert table(store).mode == "simple"


def seated(bots, *stacked, **saved):
    store = MemoryStore()
    store.save({"bots": bots, **saved})
    return table(store, stacked=stacked)


def test_computer_players_are_dealt_in_turn_from_the_right():
    # One on each side: right, you, left, dealer; then the same again.
    game = seated(2, "10", "2", "9", "7", "10", "3", "8", "K")
    game.deal()
    round_ = game.round
    assert round_.seats == ("right_in", "left_in")
    assert [c.rank for c in round_.others[0].cards] == ["10", "10"]
    assert [c.rank for c in round_.hands[0].cards] == ["2", "3"]
    assert [c.rank for c in round_.others[1].cards][:2] == ["9", "8"]


def test_computer_players_follow_basic_strategy_around_your_turn():
    # Against a 6: the player on your right stands on 12, the one on your left doubles 11.
    game = seated(2, "10", "10", "6", "6", "2", "10", "5", "K", "9", "7")
    game.deal()
    right, left = game.round.others
    assert right.value == 12 and len(right.cards) == 2
    assert len(left.cards) == 2  # Not until you have played.
    game.act(Action.STAND)
    assert (left.value, len(left.cards)) == (20, 3)
    assert all(hand.result for hand in game.round.others)


def test_the_dealer_draws_for_computer_players_when_you_have_blackjack():
    game = seated(1, "A", "10", "6", "K", "7", "10", "9")
    game.deal()
    assert game.round.over  # Your blackjack; the other seat stood on 17.
    assert len(game.round.dealer.cards) == 3
    assert game.balance == 100_750


@pytest.mark.parametrize("mode", ["betting", "simple"])
def test_rounds_with_a_full_table_keep_every_card_and_cent(mode):
    choose = random.Random(11)
    game = seated(4, mode=mode)
    for _ in range(600):
        game.start_over()
        if not game.can_deal():
            game.add_chip(500)
        before, left = game.balance, len(game.shoe.cards)
        assert game.deal()
        while not game.round.over:
            game.act(choose.choice(sorted(game.round.actions(), key=lambda a: a.value)))
        round_ = game.round
        assert len(round_.others) == 4 and all(hand.result for hand in round_.others)
        assert game.balance == before + round_.net
        assert len({id(card) for card in round_.dealt}) == len(round_.dealt)
        if not game.shuffled:
            assert len(game.shoe.cards) == left - len(round_.dealt)


def test_settings_are_saved_and_bad_values_ignored(tmp_path, monkeypatch):
    monkeypatch.setitem(table_module.DEFAULTS, "bots", 2)
    store = FileStore(tmp_path / "save.json")
    store.save({"bots": 9, "speed": "warp", "theme": 3, "sound": "no", "coach": 1})
    game = table(store)
    settings = (game.bots, game.speed, game.theme, game.sound, game.coach)
    assert settings == (2, "normal", "neon", True, False)
    game.configure("bots", 4)
    game.configure("theme", "royale")
    game.configure("speed", "warp")
    again = table(store)
    assert (again.bots, again.theme, again.speed) == (4, "royale", "normal")


def play(game, *actions):
    game.deal()
    for action in actions:
        game.act(action)


def test_finished_hands_are_added_to_the_record():
    game = table(stacked=["10", "9", "9", "8"])  # 19 against 17: a win.
    game.add_chip(2_000)
    play(game, Action.STAND)
    stats = game.stats
    assert (stats.hands, stats.wins, stats.net) == (1, 1, 2_500)


def test_a_hand_is_counted_once_however_often_the_table_is_saved():
    game = table(stacked=["10", "9", "9", "8"])
    play(game, Action.STAND)
    game.save()
    game.act(Action.STAND)  # Ignored: the round is over.
    assert game.stats.hands == 1


def test_a_blackjack_is_counted_and_pays_its_full_amount():
    game = table(stacked=["A", "9", "K", "8"])
    game.clear_bet()
    game.add_chip(10_000)
    game.deal()
    assert game.round.over
    assert (game.stats.blackjacks, game.stats.biggest_win) == (1, 15_000)


def test_hands_in_simple_mode_are_not_in_the_record():
    game = table(stacked=["10", "9", "9", "8"])
    game.set_mode("simple")
    play(game, Action.STAND)
    assert game.stats.hands == 0


def test_the_record_is_saved_between_sessions(tmp_path):
    store = FileStore(tmp_path / "save.json")
    game = table(store, stacked=["10", "9", "9", "8"])
    play(game, Action.STAND)
    assert table(store).stats == game.stats


def test_a_damaged_record_does_not_stop_the_game(tmp_path):
    path = tmp_path / "save.json"
    path.write_text(json.dumps({"balance": 99_500, "stats": {"hands": "many"}}))
    game = table(FileStore(path))
    assert (game.balance, game.stats.hands) == (99_500, 0)


def test_resetting_the_bankroll_adds_a_point_to_the_chart():
    game = table(stacked=["10", "9", "9", "8"])
    play(game, Action.STAND)
    before = len(game.stats.history)
    game.reset_bankroll()
    assert len(game.stats.history) == before + 1
    assert game.stats.history[-1] == 100_000


def test_the_simple_mode_record_is_saved_between_sessions(tmp_path):
    store = FileStore(tmp_path / "save.json")
    game = table(store, stacked=["A", "9", "K", "7", "10", "10", "8", "8"])
    game.set_mode("simple")
    game.deal()
    play(game, Action.STAND)
    again = table(store)
    assert (again.simple_stats.hands, again.simple_stats.wins, again.simple_stats.pushes) == (
        2,
        1,
        1,
    )
    assert again.simple_stats.blackjacks == 1
    assert again.score == {"win": 1, "loss": 0, "push": 1}
    assert again.stats.hands == 0


def test_clearing_the_record_only_clears_the_current_mode_and_keeps_the_bankroll(tmp_path):
    store = FileStore(tmp_path / "save.json")
    game = table(store, stacked=["10", "9", "9", "8", "10", "9", "9", "8"])
    play(game, Action.STAND)
    balance = game.balance
    game.set_mode("simple")
    play(game, Action.STAND)

    game.set_mode("betting")
    game.clear_stats()
    assert game.stats.hands == 0
    assert game.balance == balance
    assert game.simple_stats.hands == 1

    game.set_mode("simple")
    game.clear_stats()
    assert game.simple_stats.hands == 0
    assert game.score == {"win": 0, "loss": 0, "push": 0}
    again = table(store)
    assert (again.stats.hands, again.simple_stats.hands, again.balance) == (0, 0, balance)


def test_a_damaged_simple_record_does_not_stop_the_game(tmp_path):
    path = tmp_path / "save.json"
    path.write_text(json.dumps({"mode": "simple", "simple_stats": {"hands": 3, "wins": 1}}))
    game = table(FileStore(path))
    assert (game.simple_stats.hands, game.score) == (0, {"win": 0, "loss": 0, "push": 0})
