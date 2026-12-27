"""The browser's storage can refuse: it may be full, or switched off in a private window."""

import platform
import random
from types import SimpleNamespace

import pytest

from blackjack.cards import Card, Shoe
from blackjack.round import Action
from blackjack.storage import BrowserStore, FileStore
from blackjack.table import Table


class FakeStorage:
    def __init__(self):
        self.items, self.broken = {}, False

    def getItem(self, key):  # noqa: N802  (the browser's name for it)
        if self.broken:
            raise RuntimeError("SecurityError: storage is switched off")
        return self.items.get(key)

    def setItem(self, key, value):  # noqa: N802
        if self.broken:
            raise RuntimeError("QuotaExceededError: full")
        self.items[key] = value


@pytest.fixture
def browser(monkeypatch):
    storage = FakeStorage()
    monkeypatch.setattr(platform, "window", SimpleNamespace(localStorage=storage), raising=False)
    return storage


def test_the_browser_store_saves_and_loads(browser):
    store = BrowserStore()
    store.save({"balance": 5000})
    assert store.load() == {"balance": 5000}
    assert store.problem is None


def test_a_full_browser_store_does_not_crash_saving(browser):
    store = BrowserStore()
    browser.broken = True
    store.save({"balance": 5000})  # Must not raise.
    assert "full" in store.problem


def test_a_browser_store_that_is_switched_off_loads_as_empty(browser):
    browser.broken = True
    store = BrowserStore()
    assert store.load() == {}
    assert store.problem


def test_saving_is_tried_again_and_the_problem_clears(browser):
    store = BrowserStore()
    browser.broken = True
    store.save({"balance": 1})
    browser.broken = False
    store.save({"balance": 2})
    assert store.problem is None
    assert store.load() == {"balance": 2}


def test_the_game_goes_on_playing_when_nothing_can_be_saved(browser):
    browser.broken = True
    shoe = Shoe(random.Random(1), stacked=[Card.parse(c) for c in ("10", "9", "9", "8")])
    table = Table(shoe, BrowserStore())
    table.deal()
    table.act(Action.STAND)
    assert table.round.over
    assert table.save_problem


def test_a_file_that_cannot_be_written_is_reported_not_raised(tmp_path):
    store = FileStore(tmp_path / "missing" / "save.json")  # The folder does not exist.
    store.save({"balance": 1})
    assert store.problem
