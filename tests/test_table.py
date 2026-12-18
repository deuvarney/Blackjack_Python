import json
import random

import pytest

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
