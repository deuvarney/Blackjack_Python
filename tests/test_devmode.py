import json

import pytest

import main
from blackjack import devmode
from blackjack.cards import Card


def test_from_the_command_line():
    options = devmode.from_args(["--seed", "7", "--cards", "A,8,kh,T"])
    assert options.seed == 7
    assert options.cards == (Card("A", "S"), Card("8", "S"), Card("K", "H"), Card("10", "S"))
    assert options.on and not devmode.from_args([]).on


def test_a_bad_card_is_an_error_on_the_command_line():
    with pytest.raises(SystemExit):
        devmode.from_args(["--cards", "Z"])


def test_from_the_page_address():
    assert devmode.from_query("?seed=7&cards=A,8") == devmode.from_args(
        ["--seed", "7", "--cards", "A,8"]
    )
    assert not devmode.from_query("?seed=x&cards=Z").on


def test_nothing_is_saved_in_developer_mode(save_file):
    save_file.write_text(json.dumps({"balance": 500}))
    game = main.create_game(devmode.from_args(["--cards", "10,9,6,8"]))
    assert game.table.balance == 100_000
    game.press("deal")
    assert json.loads(save_file.read_text()) == {"balance": 500}
