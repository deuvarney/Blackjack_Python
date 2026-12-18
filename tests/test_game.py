import asyncio
import subprocess
import sys
import time
from pathlib import Path

import pygame
import pytest

from blackjack import storage, view
from blackjack.cards import Card
from blackjack.game import Game
from blackjack.storage import MemoryStore

ROOT = Path(__file__).resolve().parents[1]


def make_game(*stacked, store=None):
    game = Game(store=store or MemoryStore(), stacked=[Card.parse(c) for c in stacked])
    pygame.event.clear()
    return game


def click(game, name, button=1):
    """Click the middle of the button with this name."""
    game.animator.skip()
    spot = next(b.rect.center for b in view.buttons(game.table) if b.name == name)
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=button, pos=spot))
    game.update()


def key(game, code):
    game.animator.skip()
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=code))
    game.update()


def test_a_round_by_mouse():
    game = make_game("10", "9", "5", "8", "2")
    click(game, "chip25")
    click(game, "deal")
    assert game.table.round.staked == 3000
    click(game, "hit")
    click(game, "stand")
    assert game.table.round.over
    click(game, "clear")
    assert game.table.bet == 0


def test_a_round_by_keyboard():
    game = make_game("5", "9", "6", "8", "10")
    key(game, pygame.K_1)
    key(game, pygame.K_RETURN)
    key(game, pygame.K_d)
    assert game.table.round.over
    assert game.table.balance == 102_000
    key(game, pygame.K_RETURN)  # Deals again with the same bet.
    assert game.table.round.staked == 1000


def test_keys_do_nothing_out_of_turn():
    game = make_game("10", "9", "6", "8")
    for code in (pygame.K_h, pygame.K_s, pygame.K_d, pygame.K_y):
        key(game, code)
    assert game.table.round is None
    key(game, pygame.K_RETURN)
    round_ = game.table.round
    key(game, pygame.K_RETURN)
    key(game, pygame.K_1)
    assert game.table.round is round_ and game.table.bet == 500


@pytest.mark.parametrize("button", [2, 3, 4, 5])
def test_only_the_left_button_clicks(button):
    game = make_game("2", "9", "3", "8")
    click(game, "deal")
    click(game, "hit", button)
    assert len(game.table.round.hands[0].cards) == 2


def test_enter_starts_over_when_broke():
    store = MemoryStore()
    store.save({"balance": 0})
    game = make_game(store=store)
    game.update()
    key(game, pygame.K_RETURN)
    assert game.table.balance == 100_000


@pytest.mark.parametrize("hands", [1, 2, 3, 4])
@pytest.mark.parametrize("count", [1, 2, 5, 8, 12])
def test_every_card_of_a_hand_is_on_screen(count, hands):
    for index in range(hands):
        for x, _ in view.card_positions(count, 300, hands, index):
            assert 0 <= x and x + view.CARD_SIZE[0] <= view.SIZE[0]


def test_every_state_draws():
    game = make_game("8", "A", "8", "7", "8", "2", "3")
    for code in (pygame.K_RETURN, pygame.K_n, pygame.K_p, pygame.K_p, pygame.K_s):
        key(game, code)
    assert len(game.table.round.hands) == 3


def test_the_frame_rate_is_capped():
    game = make_game()
    frames = 0

    def update(dt):
        nonlocal frames
        frames += 1
        game.running = frames < 30

    game.update = update
    started = time.monotonic()
    asyncio.run(game.run())
    assert time.monotonic() - started > 0.4


def test_starts_from_another_directory(tmp_path):
    code = (
        f"import sys; sys.path.insert(0, {str(ROOT / 'src')!r})\n"
        "from blackjack.game import Game\nfrom blackjack.storage import MemoryStore\n"
        "Game(store=MemoryStore())"
    )
    subprocess.run([sys.executable, "-c", code], cwd=tmp_path, check=True)


def post_key(game, code, dt=0.0):
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=code))
    game.update(dt)


def test_a_key_during_the_deal_only_hurries_it():
    game = make_game("10", "9", "5", "8", "2")
    post_key(game, pygame.K_RETURN)
    assert game.animator.busy
    post_key(game, pygame.K_h)
    assert not game.animator.busy
    assert len(game.table.round.hands[0].cards) == 2
    post_key(game, pygame.K_h)
    assert len(game.table.round.hands[0].cards) == 3


def test_cards_arrive_one_at_a_time_and_the_hole_card_turns_before_the_dealer_draws():
    game = make_game("10", "6", "9", "10", "5")
    game.press("deal")
    cards = game.table.round.dealt
    game.update(0.05)
    assert [game.animator.look(card) is not None for card in cards] == [True, False, False, False]
    game.animator.skip()
    game.press("stand")
    hole, drawn = game.table.round.dealer.cards[1:]
    assert game.animator.look(hole)[1] is False
    assert game.animator.look(drawn) is None
    game.update(5)
    assert game.animator.look(hole)[1] is True
    assert game.animator.look(drawn) is not None
    assert not game.animator.busy


def test_the_coach_suggests_and_notes_mistakes(save_file):
    game = make_game("10", "6", "7", "10", "4", store=storage.FileStore(save_file))
    key(game, pygame.K_c)
    key(game, pygame.K_RETURN)
    assert game.advice() == "stand"
    key(game, pygame.K_h)
    assert game.note == "Basic strategy: stand  ·  mistakes: 1"
    assert make_game(store=storage.FileStore(save_file)).table.coach
