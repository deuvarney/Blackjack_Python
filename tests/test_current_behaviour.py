"""What the game did before modernization, including rules it gets wrong."""

import asyncio
import subprocess
import sys
from pathlib import Path

import pygame

import main

ROOT = Path(__file__).resolve().parents[1]


def test_deal_gives_two_cards_to_the_player_and_one_to_the_dealer(stack):
    game = stack("H2", "S9", "D3")
    assert game.player_hand.pHand == ["H2", "D3"]
    assert game.oppo_hand.pHand == ["S9"]
    assert game.in_play


def test_only_one_ace_counts_as_eleven(stack):
    game = stack("HA", "S6", "SA", "D9", "CT", "C2")
    game.hit()
    assert game.player_hand.get_value() == 21


def test_busting_loses(stack):
    game = stack("HT", "S9", "CT", "D5")
    game.hit()
    assert game.outcome == "You've busted"
    assert not game.in_play


def test_standing_on_the_better_hand_wins(stack):
    game = stack("HT", "S9", "CT", "D8")
    game.stand()
    assert game.outcome == "Player Wins :)"


def test_dealer_stops_once_ahead(stack):
    # Wrong: the dealer should draw on 13. See issue #10.
    game = stack("HT", "S6", "C2", "D7", "C5")
    game.stand()
    assert game.oppo_hand.get_value() == 13


def test_natural_ties_with_a_drawn_21(stack):
    # Wrong: a natural should win. See issue #11.
    game = stack("HA", "S5", "HK", "D6", "CT")
    assert game.outcome == "Draw"


class _Stop(Exception):
    pass


def _click(monkeypatch, pos):
    def stop():
        raise _Stop

    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: pos)
    monkeypatch.setattr(pygame.display, "update", stop)
    pygame.event.clear()
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=pos))
    try:
        asyncio.run(main.main())
    except _Stop:
        pass


def test_buttons(stack, monkeypatch):
    game = stack("H2", "S9", "D3", "C4", "C5", "C6", "C7")
    _click(monkeypatch, (280, 470))
    assert len(game.player_hand.pHand) == 3
    _click(monkeypatch, (430, 470))
    assert not game.in_play
    _click(monkeypatch, (130, 470))
    assert game.in_play


def test_starts_from_another_directory(tmp_path):
    code = f"import sys; sys.path.insert(0, {str(ROOT)!r}); import main"
    subprocess.run([sys.executable, "-c", code], cwd=tmp_path, check=True)
