"""What the game did before modernization, including rules it gets wrong."""

import subprocess
import sys
from pathlib import Path

import pygame

from blackjack.game import Game
from blackjack.round import Outcome

ROOT = Path(__file__).resolve().parents[1]


def test_deal_gives_two_cards_to_the_player_and_one_to_the_dealer(stacked_round):
    game = stacked_round("2", "9", "3")
    assert [c.rank for c in game.player.cards] == ["2", "3"]
    assert [c.rank for c in game.dealer.cards] == ["9"]
    assert game.in_play


def test_only_one_ace_counts_as_eleven(stacked_round):
    game = stacked_round("A", "6", "AH", "9", "10", "2")
    game.hit()
    assert game.player.value == 21


def test_busting_loses(stacked_round):
    game = stacked_round("10", "9", "10", "5")
    game.hit()
    assert game.outcome is Outcome.BUST


def test_standing_on_the_better_hand_wins(stacked_round):
    game = stacked_round("10", "9", "10", "8")
    game.stand()
    assert game.outcome is Outcome.WIN


def test_dealer_stops_once_ahead(stacked_round):
    # Wrong: the dealer should draw on 13. See issue #10.
    game = stacked_round("10", "6", "2", "7", "5")
    game.stand()
    assert game.dealer.value == 13


def test_natural_ties_with_a_drawn_21(stacked_round):
    # Wrong: a natural should win. See issue #11.
    game = stacked_round("A", "5", "K", "6", "10")
    assert game.outcome is Outcome.PUSH


def test_buttons():
    game = Game()

    def click(pos):
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=pos))
        game.update()

    pygame.event.clear()
    first = game.round
    click((130, 470))
    assert game.round is not first
    while not game.round.in_play:
        click((130, 470))
    click((430, 470))
    assert not game.round.in_play


def test_starts_from_another_directory(tmp_path):
    code = f"import sys; sys.path.insert(0, {str(ROOT / 'src')!r})\nfrom blackjack.game import Game; Game()"
    subprocess.run([sys.executable, "-c", code], cwd=tmp_path, check=True)
