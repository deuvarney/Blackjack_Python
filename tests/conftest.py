import os
import random
from types import SimpleNamespace

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pytest  # noqa: E402

from blackjack import storage  # noqa: E402
from blackjack import table as table_module  # noqa: E402
from blackjack.cards import Card, Shoe  # noqa: E402
from blackjack.round import Round  # noqa: E402
from blackjack.rules import RULES  # noqa: E402


def cards(*texts):
    return [Card.parse(text) for text in texts]


@pytest.fixture(autouse=True)
def save_file(tmp_path, monkeypatch):
    """Tests never touch the player's real save."""
    path = tmp_path / "save.json"
    monkeypatch.setattr(storage, "default_store", lambda: storage.FileStore(path))
    return path


@pytest.fixture(autouse=True)
def no_computer_players(monkeypatch):
    """So stacked cards go where a test says. Tests of the other seats ask for them."""
    monkeypatch.setitem(table_module.DEFAULTS, "bots", 0)


@pytest.fixture
def stacked_round():
    """A round dealt from a stacked shoe: player, dealer, player, dealer, then hits."""

    def deal(*texts, bet=1000, balance=100_000, rules=RULES):
        shoe = Shoe(random.Random(1), stacked=cards(*texts))
        return Round(shoe, bet, SimpleNamespace(balance=balance), rules)

    return deal
