import asyncio
import subprocess
import sys
import time
from pathlib import Path

import pygame
import pytest

from blackjack import view
from blackjack.game import Game

ROOT = Path(__file__).resolve().parents[1]


def click(game, pos, button=1):
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=button, pos=pos))
    game.update()


@pytest.fixture
def game():
    game = Game()
    pygame.event.clear()
    while not game.round.in_play:
        game.deal()
    return game


def test_clicking_the_buttons(game):
    click(game, (430, 470))
    assert not game.round.in_play
    first = game.round
    click(game, (130, 470))
    assert game.round is not first


@pytest.mark.parametrize("button", [2, 3, 4, 5])
def test_only_the_left_button_clicks(game, button):
    click(game, (280, 470), button)
    assert len(game.round.player.cards) == 2


@pytest.mark.parametrize("count", range(1, 13))
def test_every_card_of_a_hand_is_on_screen(count):
    for x, _ in view.card_positions(count, 300):
        assert 0 <= x and x + view.CARD_SIZE[0] <= view.SIZE[0]


def test_the_frame_rate_is_capped():
    game = Game()
    frames = 0

    def update():
        nonlocal frames
        frames += 1
        game.running = frames < 30

    game.update = update
    started = time.monotonic()
    asyncio.run(game.run())
    assert time.monotonic() - started > 0.4


def test_starts_from_another_directory(tmp_path):
    code = f"import sys; sys.path.insert(0, {str(ROOT / 'src')!r})\nfrom blackjack.game import Game; Game()"
    subprocess.run([sys.executable, "-c", code], cwd=tmp_path, check=True)
