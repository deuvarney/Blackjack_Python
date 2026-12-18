import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pytest  # noqa: E402

import main  # noqa: E402


@pytest.fixture
def stack(monkeypatch):
    """Stack the deck (player, dealer, player, then hits) and deal."""

    def deal(*cards):
        class Stacked(main.Deck):
            def shuffle(self):
                self.cardies = [[c[0], c[1]] for c in reversed(cards)]

        monkeypatch.setattr(main, "Deck", Stacked)
        main.deal()
        return main

    return deal
