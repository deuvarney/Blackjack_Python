import asyncio
import math
import platform
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pygame
import pytest

from blackjack import avatars, counting, storage, themes, view
from blackjack import game as game_module
from blackjack import layout as layout_module
from blackjack import rules as rules_module
from blackjack import scene as scene_module
from blackjack.cards import Card
from blackjack.flags import Flags
from blackjack.game import Game
from blackjack.hand import Hand
from blackjack.rules import RULES
from blackjack.storage import MemoryStore

ROOT = Path(__file__).resolve().parents[1]


def make_game(*stacked, store=None):
    game = Game(store=store or MemoryStore(), stacked=[Card.parse(c) for c in stacked])
    pygame.event.clear()
    return game


def click(game, name, button=1):
    """Click the middle of the button with this name."""
    game.animator.skip()
    spot = next(b.rect.center for b in game.buttons() if b.name == name)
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


def shown_text(game, monkeypatch):
    """Every piece of text the game draws, in order."""
    shown = []
    original = game.view.canvas.text

    def text(words, *args, **kwargs):
        shown.append(words)
        return original(words, *args, **kwargs)

    monkeypatch.setattr(game.view.canvas, "text", text)
    return shown


def test_developer_mode_shows_the_frame_rate_and_frame_time(monkeypatch):
    game = Game(store=MemoryStore(), dev=True)
    shown = shown_text(game, monkeypatch)
    for _ in range(60):
        game.update(1 / 60)
    assert "DEV: nothing is saved  ·  60.0 fps  ·  16.7 ms" in shown


def test_the_frame_rate_is_not_shown_in_normal_play(monkeypatch):
    game = make_game()
    shown = shown_text(game, monkeypatch)
    for _ in range(60):
        game.update(1 / 60)
    assert "DEV: nothing is saved" not in shown
    assert not any("fps" in words for words in shown)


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
    assert not game.animator.look(hole).face_up
    assert game.animator.look(drawn) is None
    game.update(5)
    assert game.animator.look(hole).face_up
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


def test_switching_modes_by_mouse_and_keyboard():
    game = make_game("10", "9", "8", "8")
    click(game, "mode_simple")
    assert game.table.simple
    assert {b.name for b in view.buttons(game.table) if b.enabled} == {
        "deal",
        "mode_betting",
        "settings",
        "help",
    }
    click(game, "deal")
    shown = {b.name for b in view.buttons(game.table)}
    assert {"hit", "stand"} <= shown and not shown & {"double", "split", "surrender"}
    key(game, pygame.K_m)  # Not mid-hand.
    assert game.table.simple
    key(game, pygame.K_s)
    key(game, pygame.K_m)
    assert not game.table.simple


def shift_click(game, name):
    pygame.key.set_mods(pygame.KMOD_SHIFT)
    try:
        click(game, name)
    finally:
        pygame.key.set_mods(0)


def test_shift_takes_a_chip_off_the_bet():
    game = make_game()
    click(game, "chip100")
    click(game, "chip25")
    shift_click(game, "chip25")
    assert game.table.bet == 10_500
    shift_click(game, "chip100")
    shift_click(game, "chip25")  # More than is left: nothing happens.
    assert game.table.bet == 500
    shift_click(game, "chip5")
    assert game.table.bet == 0 and not game.table.can_deal()


def test_shift_and_a_number_key_takes_a_chip_off():
    game = make_game()
    key(game, pygame.K_2)
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2, mod=pygame.KMOD_LSHIFT))
    game.update()
    assert game.table.bet == 500


def test_the_shoe_count_drops_one_card_at_a_time():
    game = make_game("10", "9", "5", "8")
    full = game.table.shoe.size

    def shown():
        return len(game.table.shoe.cards) + game.animator.waiting

    game.press("deal")
    seen = [shown()]
    for _ in range(200):
        game.update(0.02)
        if shown() != seen[-1]:
            seen.append(shown())
    assert seen == [full - 1, full - 2, full - 3, full - 4]


def test_a_card_can_be_seen_turning():
    game = make_game("10", "9", "5", "8")
    game.press("deal")
    card = game.table.round.dealt[0]
    turning = 0.0
    for _ in range(100):
        game.update(0.02)
        look = game.animator.look(card)
        if look and 0 < look.turn < 1:
            turning += 0.02
    assert turning > 0.5


def test_the_settings_menu_by_mouse_and_keyboard():
    game = make_game("10", "9", "5", "8")
    click(game, "settings")
    assert game.menu
    click(game, "set_bots_3")
    click(game, "set_speed_2")
    click(game, "set_theme_2")
    click(game, "set_lights_1")
    click(game, "set_sound_0")
    table = game.table
    assert (table.bots, table.speed, table.theme, table.sound) == (3, "fast", "royale", "off")
    assert not table.lights
    assert game.animator.pace == 0.5
    key(game, pygame.K_RETURN)  # The table is not listening while the menu is open.
    assert table.round is None
    key(game, pygame.K_ESCAPE)
    assert not game.menu
    key(game, pygame.K_RETURN)
    assert len(table.round.others) == 3


def test_resetting_the_bankroll_takes_two_presses():
    store = MemoryStore()
    store.save({"balance": 5_000})
    game = make_game(store=store)
    game.press("settings")
    game.press("reset")
    assert game.table.balance == 5_000 and game.confirm_reset
    game.press("reset")
    assert game.table.balance == 100_000 and not game.menu


def test_rounds_with_a_full_table_draw_without_trouble():
    game = make_game()
    game.press("settings")
    game.press("set_bots_4")
    game.press("close")
    for _ in range(12):
        key(game, pygame.K_RETURN)
        for _ in range(5):
            key(game, pygame.K_n)
            key(game, pygame.K_s)
        assert game.table.round.over
        game.update(20)


@pytest.mark.parametrize("seat", list(view.SEAT_SPOTS))
def test_computer_players_cards_are_on_screen(seat):
    for count in range(1, 12):
        for x, y in view.seat_positions(seat, count):
            assert 0 <= x and x + view.CARD_SIZE[0] * view.BOT_SCALE <= view.SIZE[0]
            assert y >= 0


def test_every_face_can_pull_every_expression():
    make_game()
    for persona in [*avatars.PEOPLE.values(), avatars.DEALER]:
        source = avatars.SOURCE_SIZE["dealer_hires" if persona == avatars.DEALER else "seat"]
        assert [layer.get_size() for layer in avatars.layers(persona)] == [(source,) * 2] * 3
        for expression in avatars.EXPRESSIONS:
            mood = avatars.Mood(1)
            for gaze in (-1, 0, 1):
                avatars.portrait(persona, mood.update(gaze * 5.0, expression, gaze))


def test_faces_move_in_small_steps():
    mood = avatars.Mood(1)
    before = mood.update(0.0, "neutral", -1)
    biggest = dict.fromkeys(("yaw", "gaze", "curve", "open", "lid"), 0.0)
    for frame in range(1, 121):
        pose = mood.update(frame / 60, "surprised", 1)
        for name in biggest:
            biggest[name] = max(biggest[name], abs(pose[name] - before[name]))
        before = pose
    assert pose["yaw"] > 0.4 and pose["open"] > 0.07  # It gets there,
    assert biggest["yaw"] < 0.08 and biggest["gaze"] < 0.15  # a little at a time.
    assert biggest["open"] < 0.008 and biggest["lid"] < 0.05


def outside_the_circle(picture):
    """How many clearly visible pixels of a player's picture lie beyond their frame."""
    centre = pygame.math.Vector2(picture.get_width() / 2, avatars.MARGIN + avatars.SIZE / 2)
    return sum(
        picture.get_at((x, y)).a > 100 and centre.distance_to((x, y)) > avatars.SIZE / 2 + 1.5
        for x in range(picture.get_width())
        for y in range(picture.get_height())
    )


def test_a_head_only_leaves_its_frame_when_the_player_leans_in():
    make_game()
    mood = avatars.Mood(1)
    mood.lean_at = 5.0
    for persona in avatars.PEOPLE.values():
        pose = mood.update(0.0, "neutral")
        _, resting = avatars.parts(persona, pose)
        _, leaning = avatars.parts(persona, {**pose, "pop": 1.0})
        assert outside_the_circle(resting) == 0
        assert outside_the_circle(leaning) > 100


def test_with_portraits_v2_a_head_is_out_of_its_frame_all_the_time():
    make_game()
    mood = avatars.Mood(1, rest=avatars.OUT_AT_REST)
    mood.lean_at = 1000.0
    pops = [mood.update(frame / 60, "neutral")["pop"] for frame in range(600)]
    assert min(pops) > 0.8  # From the first frame, and for good.
    calm = avatars.Mood(1, rest=avatars.OUT_AT_REST)
    assert all(calm.update(frame / 60, "neutral", calm=True)["pop"] > 0.8 for frame in range(300))
    for persona in avatars.PEOPLE.values():
        pose = {**avatars.Mood(1).update(0.0, "neutral"), "pop": avatars.OUT_AT_REST}
        assert outside_the_circle(avatars.parts(persona, pose)[1]) > 100


def test_a_head_leans_further_out_than_it_rests():
    mood = avatars.Mood(1, rest=avatars.OUT_AT_REST)
    mood.lean_at = 1.0
    pops = [mood.update(frame / 60, "neutral")["pop"] for frame in range(240)]
    assert max(pops) > 0.97 and pops[-1] < 0.9


def test_the_game_draws_the_classic_portraits_without_the_flag():
    modern = Game(store=MemoryStore(), flags=Flags.parse("portraits_v2"))
    classic = Game(store=MemoryStore(), flags=Flags.parse("-portraits_v2"))
    assert modern.view.people is avatars.PEOPLE and classic.view.people is avatars.CLASSIC_PEOPLE
    assert classic.view.dealer_persona.classic and not modern.view.dealer_persona.classic
    assert all(mood.rest == 0 for mood in classic.view.moods.values())
    assert all(mood.rest == avatars.OUT_AT_REST for mood in modern.view.moods.values())
    for persona in [*avatars.CLASSIC_PEOPLE.values(), avatars.CLASSIC_DEALER]:
        assert avatars.layers(persona)[1] is not avatars.layers(persona._replace(classic=False))[1]


def test_a_head_keeps_its_shadow_while_its_picture_is_unchanged():
    make_game()
    persona = avatars.PEOPLE["left_in"]
    pose = {**avatars.Mood(1).update(0.0), "pop": 1.0}
    _, front = avatars.parts(persona, pose, 1.0)
    first = avatars.cast(persona, pose, 1.0, front)
    assert avatars.cast(persona, dict(pose), 1.0, front) is first


def test_leaning_in_comes_and_goes_smoothly():
    mood = avatars.Mood(1)
    mood.lean_at = 1.0
    pops = [mood.update(frame / 60, "neutral")["pop"] for frame in range(240)]
    assert pops[0] == 0 and max(pops) > 0.9 and pops[-1] < 0.1
    assert max(abs(b - a) for a, b in zip(pops, pops[1:], strict=False)) < 0.07


def test_a_reaction_makes_a_player_lean_in_once():
    mood = avatars.Mood(1)
    mood.lean_at = 100.0
    pops = [mood.update(frame / 60, "grin")["pop"] for frame in range(300)]
    assert max(pops) > 0.9 and pops[-1] < 0.05


def test_a_blink_closes_and_opens_gradually():
    shut = [avatars.blink_amount(frame / 60) for frame in range(15)]
    assert shut[0] == shut[-1] == 0 and max(shut) > 0.95
    assert sum(0 < amount < 0.95 for amount in shut) >= 6


def test_a_total_is_not_shown_before_its_card_has_turned():
    game = make_game("10", "9", "5", "8")
    game.press("deal")
    up = game.table.round.dealer.cards[0]
    game.update(0.05)
    assert not game.animator.settled(up)
    game.update(5)
    assert game.animator.settled(up)


def test_computer_players_hold_their_cards_in_a_fan():
    game = make_game("10", "9", "5", "8", "7", "6")
    game.press("settings")
    game.press("set_bots_1")
    game.press("close")
    game.press("deal")
    game.animator.skip()
    first, second = game.table.round.others[0].cards[:2]
    left, right = game.animator.look(first), game.animator.look(second)
    assert left.spin > 0 > right.spin  # Turned away from each other.
    assert 0 < right.pos[0] - left.pos[0] < view.CARD_SIZE[0] * view.BOT_SCALE / 2  # Overlapping.
    for card in game.table.round.hands[0].cards:
        assert game.animator.look(card).spin == 0


@pytest.mark.parametrize(
    "ranks, words, colour",
    [
        (("A", "6"), "SOFT", view.SOFT),
        (("10", "6"), "HARD", view.HARD),
        (("A", "6", "10"), "HARD", view.HARD),
    ],
)
def test_hard_and_soft_totals_are_told_apart_by_colour(ranks, words, colour):
    hand = Hand([Card.parse(rank) for rank in ranks])
    (word, small, ink), (number, big, _) = view.total_spans(hand)
    assert (word, ink, number) == (words, colour, str(hand.value))
    assert big >= 2 * small


@pytest.mark.parametrize("theme", list(themes.THEMES))
def test_every_theme_plays_a_round_with_and_without_lights(theme):
    store = MemoryStore()
    store.save({"theme": theme, "bots": 4})
    game = make_game(store=store)
    for lights_on in ("set_lights_0", "set_lights_1"):
        game.press("settings")
        game.press(lights_on)
        game.press("close")
        game.press("deal")
        for _ in range(6):
            game.animator.skip()
            game.press("decline")
            game.press("stand")
        game.update(0.05)
        game.update(20)
        assert game.table.round.over


def test_a_win_throws_confetti_once_and_it_clears():
    game = make_game("A", "9", "K", "7")
    game.press("deal")
    lights = game.view.lights
    for _ in range(100):
        game.update(0.05)
        if lights.confetti:
            break
    assert lights.confetti
    for _ in range(100):
        game.update(0.05)
    assert not lights.confetti


def footprint(position, scale, angle=0.0):
    """The box a card covers on the table, turned or not."""
    width, height = view.CARD_SIZE[0] * scale, view.CARD_SIZE[1] * scale
    turn = math.radians(angle)
    across = width * abs(math.cos(turn)) + height * abs(math.sin(turn))
    down = width * abs(math.sin(turn)) + height * abs(math.cos(turn))
    box = pygame.Rect(0, 0, across, down)
    box.center = (position[0] + width / 2, position[1] + height / 2)
    return box


def neighbours():
    """Everything belonging to the computer players sitting closest to you."""
    boxes = []
    for seat in ("left_in", "right_in"):
        face = pygame.Rect(0, 0, avatars.SIZE, avatars.SIZE)
        face.center = view.SEAT_SPOTS[seat]
        boxes.append(face)
        for held in range(2, 7):
            spots = zip(view.seat_positions(seat, held), view.seat_angles(held), strict=True)
            boxes += [footprint(spot, view.BOT_SCALE, angle) for spot, angle in spots]
    return boxes


@pytest.mark.parametrize("hands", [1, 2, 3, 4])
def test_your_cards_stay_clear_of_the_players_beside_you(hands):
    others = neighbours()
    for count in range(2, 12):
        for index in range(hands):
            scale = view.card_scale(hands, True)
            for spot in view.card_positions(count, view.PLAYER_Y, hands, index, True):
                assert footprint(spot, scale).collidelist(others) == -1, (count, index, spot)


def test_confetti_does_not_replay_when_the_lights_come_back_on():
    store = MemoryStore()
    store.save({"lights": False})
    game = make_game("A", "9", "K", "7", store=store)
    game.press("deal")
    for _ in range(100):
        game.update(0.05)
    game.press("settings")
    game.press("set_lights_0")
    game.press("close")
    game.update(0.05)
    assert not game.view.lights.confetti


def resize(game, width, height):
    game.window.size = (width, height)
    game.update()


def click_at_size(game, name):
    """Click a button where it is now drawn in the window."""
    spot = next(b.rect.center for b in game.buttons() if b.name == name)
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=game.canvas.at(spot)))
    game.update()


@pytest.mark.parametrize(
    ("size", "scale", "corner"),
    [
        ((2048, 1536), 2, (0, 0)),
        ((1024, 1000), 1, (0, 116)),  # Tall: bars above and below.
    ],
)
def test_the_table_fills_the_window_and_clicks_land(size, scale, corner):
    game = make_game()
    resize(game, *size)
    assert game.canvas.scale == scale
    assert game.canvas.area.topleft == corner
    click_at_size(game, "chip100")
    click_at_size(game, "deal")
    assert game.table.round is not None


def test_without_the_wide_layout_a_wide_window_has_bars_at_the_sides():
    game = Game(store=MemoryStore(), flags=Flags.parse("-wide_layout"))
    resize(game, 1600, 768)
    assert game.canvas.scale == 1 and game.canvas.area.topleft == (288, 0)
    assert game.layout is layout_module.STANDARD


def test_a_wide_window_gets_the_shorter_table_and_the_clicks_still_land():
    game = make_game()
    resize(game, 892, 412)
    assert game.layout is layout_module.COMPACT and view.SIZE == (1024, 570)
    assert game.canvas.size == (1024, 570)
    assert game.canvas.scale == pytest.approx(412 / 570)
    assert game.canvas.area.height == 412  # It uses the whole height now.
    click_at_size(game, "chip100")
    click_at_size(game, "deal")
    assert game.table.round is not None
    resize(game, 1024, 768)  # And back, when the window is 4:3 again.
    assert game.layout is layout_module.STANDARD and view.SIZE == (1024, 768)
    assert game.animator.shoe_pos == view.SHOE_POS == (848, 172)


def test_switching_the_wide_layout_off_in_settings_changes_it_at_once():
    game = make_game()
    resize(game, 892, 412)
    assert game.layout is layout_module.COMPACT
    game.press("settings")
    game.press("features")
    game.press("flag_wide_layout_0")
    assert game.layout is layout_module.STANDARD


def test_mouse_positions_are_in_window_points():
    game = make_game()
    game.canvas.surface = pygame.Surface((1024, 768))  # Replacing the window frees its own.
    game.window = SimpleNamespace(size=(512, 384))  # Two pixels to the point.
    assert game.table_point((100, 50)) == (200, 100)


@pytest.mark.parametrize("size", [(2048, 1536), (760, 700), (40, 30)])
def test_everything_draws_at_any_size(size):
    store = MemoryStore()
    store.save({"bots": 4})
    game = make_game(store=store)
    resize(game, *size)
    game.press("deal")
    for _ in range(60):
        game.update(0.1)
    game.press("settings")
    game.update(0.1)


def test_f_switches_fullscreen():
    game = make_game()
    key(game, pygame.K_f)
    assert game.fullscreen
    key(game, pygame.K_F11)
    assert not game.fullscreen


@pytest.mark.parametrize(
    ("page", "ratio", "expected"),
    [
        ((1400, 900), 1, (1200, 900)),
        ((1400, 900), 2, (1536, 1152)),  # Stops short of the screen, for speed.
        ((400, 700), 1, (1024, 768)),  # A small page shrinks the table itself.
    ],
)
def test_the_web_canvas_follows_the_page(monkeypatch, page, ratio, expected):
    window = SimpleNamespace(innerWidth=page[0], innerHeight=page[1], devicePixelRatio=ratio)
    monkeypatch.setattr(platform, "window", window, raising=False)
    assert game_module._browser_size() == expected


def near_the_cut(game):
    """Leave the shoe past the cut card, so the next deal shuffles it."""
    game.table.shoe.cards = game.table.shoe.cards[:60]
    assert game.table.shoe.needs_shuffle


def test_a_reshuffle_is_shown_before_the_first_card_is_dealt():
    game = make_game("10", "9", "5", "8")
    near_the_cut(game)
    game.press("deal")
    animator = game.animator
    assert game.table.shuffled and game.table.shuffled_from == 60
    assert animator.shuffling() == 0 and animator.busy
    cards = game.table.round.dealt
    game.update(0.05)
    assert all(animator.look(card) is None for card in cards)  # Nothing is dealt yet.
    game.update(animator.shuffle_for)
    assert animator.shuffling() is None
    game.update(0.05)
    assert animator.look(cards[0]) is not None


def test_the_shoe_count_climbs_and_the_discards_fall_while_shuffling():
    game = make_game("10", "9", "5", "8")
    near_the_cut(game)
    game.press("deal")
    shoe_counts = []
    original = scene_shoe = game_module.view.scene.shoe

    def record(canvas, back, remaining, *rest):
        shoe_counts.append(remaining)
        original(canvas, back, remaining, *rest)

    game_module.view.scene.shoe = record
    try:
        for _ in range(10):
            game.update(game.animator.shuffle_for / 10)
    finally:
        game_module.view.scene.shoe = scene_shoe
    shuffling = shoe_counts[:-1]
    assert shuffling == sorted(shuffling) and shuffling[0] < shuffling[-1]
    assert shuffling[0] >= 60 and shuffling[-1] <= game.table.shoe.size


def test_a_key_hurries_the_shuffle_and_the_deal_still_follows():
    game = make_game("10", "9", "5", "8")
    near_the_cut(game)
    post_key(game, pygame.K_RETURN)
    assert game.animator.shuffling() is not None
    post_key(game, pygame.K_h)  # Only hurries.
    assert game.animator.shuffling() is None
    assert len(game.table.round.hands[0].cards) == 2


def test_no_shuffle_when_the_shoe_does_not_need_one():
    game = make_game("10", "9", "5", "8")
    game.press("deal")
    assert game.animator.shuffling() is None
    assert not game.table.shuffled


def test_the_shuffle_is_slower_at_a_slow_card_speed():
    times = {}
    for speed in ("fast", "slow"):
        game = make_game("10", "9", "5", "8")
        game.table.configure("speed", speed)
        game.animator.pace = game_module.PACES[speed]
        near_the_cut(game)
        game.press("deal")
        times[speed] = game.animator.shuffle_for
    assert times["fast"] < times["slow"]


def shown_words(game, monkeypatch):
    """Every word a badge shows during the next update, as one list."""
    words = []
    original = game.view.badge

    def record(centre, lines, border=None):
        words.extend(span[0] for line in lines for span in line)
        original(centre, lines, border)

    monkeypatch.setattr(game.view, "badge", record)
    return words


@pytest.mark.parametrize(
    ("cards", "word"),
    [
        (("10", "6", "6", "9", "10"), "BUST"),  # Hit a 16 and bust.
        (("A", "6", "K", "9"), "BLACKJACK"),  # Dealt a natural.
    ],
)
def test_your_total_shows_once_your_cards_land_while_the_dealer_is_still_busy(
    cards, word, monkeypatch
):
    game = make_game(*cards)
    game.press("deal")
    if word == "BUST":
        game.animator.skip()
        game.press("hit")
    mine = game.table.round.hands[0].cards
    words = shown_words(game, monkeypatch)
    while not all(game.animator.settled(card) for card in mine):
        game.update(0.02)
    assert game.table.round.over and game.animator.busy  # The dealer is still turning cards.
    words.clear()
    game.update(0.0)
    assert word in words


def play_hands(game, count):
    """Play hands quickly, standing on everything."""
    for _ in range(count):
        game.press("deal")
        game.animator.skip()
        if game.table.round.phase.value == "insurance":
            game.press("decline")
        while not game.table.round.over:
            game.press("stand")
        game.animator.skip()


def test_statistics_open_from_the_table_by_key_and_close_the_same_way():
    game = make_game()
    key(game, pygame.K_t)
    assert game.menu == "stats"
    assert [b.name for b in game.buttons()] == ["close"]
    key(game, pygame.K_t)
    assert not game.menu


def test_statistics_close_with_escape_and_with_done():
    game = make_game()
    key(game, pygame.K_t)
    key(game, pygame.K_ESCAPE)
    assert not game.menu
    key(game, pygame.K_t)
    click(game, "close")
    assert not game.menu


def test_statistics_open_from_the_settings_menu():
    game = make_game()
    click(game, "settings")
    assert "stats" in {b.name for b in game.buttons()}
    click(game, "stats")
    assert game.menu == "stats"


def test_other_keys_do_nothing_while_statistics_are_open():
    game = make_game()
    key(game, pygame.K_t)
    key(game, pygame.K_RETURN)
    assert game.table.round is None


@pytest.mark.parametrize("hands", [0, 1, 12])
@pytest.mark.parametrize("theme", sorted(themes.THEMES))
def test_statistics_draw_for_every_theme_with_any_record(hands, theme):
    game = make_game()
    game.table.configure("theme", theme)
    play_hands(game, hands)
    key(game, pygame.K_t)
    game.update(0.1)
    assert game.table.stats.hands == hands


def test_statistics_draw_when_the_record_is_all_one_value():
    game = make_game()
    game.table.stats.record(0, False, 100_000)  # A push: the chart is a flat line.
    key(game, pygame.K_t)
    game.update(0.1)


@pytest.mark.parametrize("count", [1, 40, 156, 312])
def test_the_discard_pile_is_centred_in_its_outline(count):
    from blackjack import scene

    front, depth = scene.discard_pile(count, 312)
    rise = depth * 0.6
    # Front card, side edge and top edge together.
    box = pygame.Rect(front.x, front.y - rise, front.w + depth, front.h + rise)
    outline = scene.DISCARD_SPOT.inflate(
        14 + scene.DISCARD_DEPTH, 14 + round(scene.DISCARD_DEPTH * 0.6)
    )
    assert abs(box.centerx - scene.DISCARD_SPOT.centerx) <= 1
    assert abs(box.centery - scene.DISCARD_SPOT.centery) <= 1
    assert outline.contains(box.inflate(-2, -2))


def count_figures(monkeypatch):
    calls = []
    original = avatars._figure

    def counting(persona, pose, pop=0.0):
        calls.append(persona.name)
        return original(persona, pose, pop)

    monkeypatch.setattr(avatars, "_figure", counting)
    return calls


def test_an_unchanged_pose_reuses_its_picture():
    make_game()  # The pictures need a display.
    pose = avatars.Mood(1).update(0.0)
    persona = avatars.PEOPLE["left_in"]
    first = avatars.parts(persona, pose, 1.0)
    assert avatars.parts(persona, dict(pose), 1.0) is first
    assert avatars.parts(persona, {**pose, "yaw": pose["yaw"] + 0.5}, 1.0) is not first
    assert avatars.parts(persona, pose, 2.0) is not first  # A different size is a new picture.


def test_faces_are_redrawn_at_most_thirty_times_a_second(monkeypatch):
    game = make_game()
    game.table.configure("bots", 2)
    for _ in range(10):
        game.update(1 / 60)
    calls = count_figures(monkeypatch)
    for _ in range(60):  # One second at 60 frames a second.
        game.update(1 / 60)
    for name in ("Iris", "Max"):
        assert calls.count(name) <= 32  # 30, and a frame either side.
    assert calls.count("Iris") > 20  # But they do still move.


def test_faces_still_follow_a_long_frame_in_one_step():
    game = make_game()
    game.update(1 / 60)
    game.update(0.5)  # The browser stalled: the faces catch up at once.
    game.update(1 / 60)
    assert all(
        game.view.time - t <= 1 / 30 + 1e-9 for t in game.view.face_time.values()
    )  # None is left behind.


def test_the_faces_take_turns_so_no_frame_draws_them_all(monkeypatch):
    game = make_game()
    game.table.configure("bots", 4)
    for _ in range(10):
        game.update(1 / 60)
    calls, per_frame = count_figures(monkeypatch), []
    for _ in range(30):
        calls.clear()
        game.update(1 / 60)
        per_frame.append(len(calls))
    assert max(per_frame) <= 3 and min(per_frame) >= 1  # Of five faces.


def test_the_other_themes_are_drawn_while_the_settings_are_open():
    from blackjack import scene

    game = make_game()
    game.table.configure("theme", "neon")
    game.update(0.1)
    click(game, "settings")
    for _ in range(60):  # Over two seconds: each theme takes a turn.
        game.update(0.05)
    misses = scene.backdrop.cache_info().misses
    for theme in themes.THEMES:
        game.table.configure("theme", theme)
        game.update(0.05)
    assert scene.backdrop.cache_info().misses == misses  # Choosing one draws nothing new.


def test_a_record_is_cleared_by_pressing_twice_and_only_that_mode_s():
    game = make_game()
    play_hands(game, 3)
    key(game, pygame.K_t)
    assert "clear_record" in {b.name for b in game.buttons()}
    click(game, "clear_record")
    assert game.table.stats.hands == 3  # Asked, not done.
    assert next(b.label for b in game.buttons() if b.name == "clear_record").startswith("Press")
    click(game, "clear_record")
    assert game.table.stats.hands == 0
    assert "clear_record" not in {b.name for b in game.buttons()}  # Nothing left to clear.


def test_pressing_something_else_calls_off_a_clear():
    game = make_game()
    play_hands(game, 1)
    key(game, pygame.K_t)
    click(game, "clear_record")
    click(game, "close")
    key(game, pygame.K_t)
    click(game, "clear_record")
    assert game.table.stats.hands == 1


def test_simple_mode_has_its_own_statistics_screen_without_money():
    game = make_game()
    click(game, "mode_simple")
    play_hands(game, 4)
    assert game.table.simple_stats.hands == 4
    key(game, pygame.K_t)
    game.update(0.1)
    labels = [label for label, _, _ in view.statistic_tiles(game.table.record, simple=True)]
    assert "NET RESULT" not in labels and "HANDS" in labels


def watch_pose(mood, seconds, **kwargs):
    poses = [mood.update(step / 30, **kwargs) for step in range(int(seconds * 30))]
    return {
        key: {round(pose[key], 6) for pose in poses}
        for key in ("yaw", "tilt", "breath", "blink", "pop")
    }


def test_a_calm_face_does_not_fidget():
    moving = watch_pose(avatars.Mood(2), 40)
    still = watch_pose(avatars.Mood(2), 40, calm=True)
    assert len(moving["yaw"]) > 1 and len(moving["breath"]) > 1  # Not still when not calm.
    assert all(len(values) == 1 for values in still.values()), still


def test_a_calm_face_still_answers_the_table():
    mood = avatars.Mood(2)
    calm = [mood.update(step / 30, "surprised", calm=True) for step in range(60)]
    assert calm[-1]["open"] > 0.05  # Mouth open: it reacted.


def test_reduced_motion_turns_off_the_light_show_and_cuts_card_movement():
    game = make_game("10", "9", "5", "8")
    game.configure("motion", 1)
    assert game.table.calm and not game.table.light_show and game.table.lights
    assert game.animator.pace < 0.1
    game.press("deal")
    game.update(0.3)
    assert not game.animator.busy  # Dealt almost at once.


def test_reduced_motion_is_a_setting_in_the_menu_and_is_saved(save_file):
    game = make_game(store=storage.FileStore(save_file))
    click(game, "settings")
    click(game, "set_motion_1")
    assert game.table.motion == "reduced"
    assert make_game(store=storage.FileStore(save_file)).table.motion == "reduced"
    game.update(0.1)


def test_the_browsers_reduced_motion_preference_is_followed_until_the_player_chooses(monkeypatch):
    game = make_game()
    monkeypatch.setattr(game_module, "_prefers_reduced_motion", lambda: True)
    monkeypatch.setattr(game_module.sys, "platform", "emscripten")
    game.table.motion = "full"
    game.follow_system_motion()
    assert game.table.motion == "reduced"
    game.table.store.save({"motion": "full"})  # The player has chosen.
    game.table.motion = "full"
    game.follow_system_motion()
    assert game.table.motion == "full"


def slow_game(flag):
    from blackjack.flags import Flags

    game = Game(store=MemoryStore(), flags=Flags(["adaptive_quality"] if flag else []))
    pygame.event.clear()
    for _ in range(200):  # Eight seconds of frames at 25 a second.
        game.update(1 / 25)
    return game


def test_quality_does_not_change_unless_the_flag_is_on():
    game = slow_game(flag=False)
    assert game.quality.level == 2 and game.view.lit


def test_with_the_flag_slow_frames_switch_the_lights_off_and_redraw_faces_less(monkeypatch):
    game = slow_game(flag=True)
    assert game.quality.level < 2
    assert not game.view.lit and game.view.face_rate < 30
    calls = count_figures(monkeypatch)
    for _ in range(50):
        game.update(1 / 25)
    seconds = 2.0
    assert calls.count("Iris") <= seconds * game.view.face_rate + 2


def test_a_slow_game_still_plays_a_whole_round():
    game = slow_game(flag=True)
    game.table.add_chip(500)
    play_hands(game, 2)
    assert game.table.stats.hands == 2


def test_the_number_keys_are_the_chips_of_the_table():
    store = MemoryStore()
    store.save({"balance": 3_000_000, "best": 3_000_000})
    game = Game(store=store, flags=Flags.parse("high_stakes"))
    pygame.event.clear()
    game.configure("stakes", 2)
    assert game.table.stakes == "High"
    game.table.clear_bet()
    key(game, pygame.K_3)
    assert game.table.bet == 250_000


def test_the_stakes_row_is_in_the_settings_only_when_the_flag_is_on():
    on = Game(store=MemoryStore(), flags=Flags.parse("high_stakes"))
    off = Game(store=MemoryStore(), flags=Flags.parse("-high_stakes"))
    assert any(b.name.startswith("set_stakes_") for b in view._menu_buttons(on.table, False))
    assert not any(b.name.startswith("set_stakes_") for b in view._menu_buttons(off.table, False))


def features_game(store=None, flags="", stacked=()):
    game = Game(
        store=store or MemoryStore(),
        flags=Flags.parse(flags),
        stacked=[Card.parse(c) for c in stacked],
    )
    pygame.event.clear()
    return game


def test_features_are_switched_in_the_settings_and_the_choice_is_saved():
    store = MemoryStore()
    game = features_game(store)
    assert game.flags["high_stakes"] and not game.flags["adaptive_quality"]
    click(game, "settings")
    click(game, "features")
    assert game.menu == "features"
    click(game, "flag_adaptive_quality_1")
    click(game, "flag_portraits_v2_0")
    assert game.quality.enabled and game.view.people is avatars.CLASSIC_PEOPLE
    assert store.load()["flags"] == {"adaptive_quality": True, "portraits_v2": False}
    click(game, "close")
    again = features_game(store)  # The next session starts the same way.
    assert again.flags["adaptive_quality"] and not again.flags["portraits_v2"]
    assert again.quality.enabled and again.view.people is avatars.CLASSIC_PEOPLE


def test_switching_off_the_higher_stakes_moves_to_the_low_table():
    store = MemoryStore()
    store.save({"balance": 3_000_000, "best": 3_000_000})
    game = features_game(store)
    game.configure("stakes", 2)
    assert game.table.stakes == "High"
    game.press("settings")
    game.press("features")
    game.press("flag_high_stakes_0")
    assert game.table.stakes == "Low" and game.table.rules.max_bet == 50_000
    assert not any(b.name.startswith("set_stakes_") for b in view.buttons(game.table, menu=True))
    game.press("flag_high_stakes_1")
    assert game.table.unlocked("High")  # What was earned is still there.


def test_a_feature_named_on_the_command_line_cannot_be_changed_in_settings():
    game = features_game(flags="-portraits_v2")
    game.press("settings")
    game.press("features")
    names = {b.name for b in game.buttons() if b.enabled}
    assert "flag_portraits_v2_1" not in names
    assert "flag_adaptive_quality_1" in names


def test_the_stakes_feature_waits_for_the_end_of_the_hand():
    game = features_game(stacked=["10", "9", "5", "8"])  # Not a dealt blackjack, which ends it.
    game.press("deal")
    game.press("settings")
    game.press("features")
    assert "flag_high_stakes_0" not in {b.name for b in game.buttons() if b.enabled}


def test_damaged_saved_features_are_ignored():
    store = MemoryStore()
    store.save({"flags": {"adaptive_quality": "yes", "nonsense": True, "high_stakes": False}})
    game = features_game(store)
    assert not game.flags["adaptive_quality"] and not game.flags["high_stakes"]
    store.save({"flags": 5})
    assert features_game(store).flags["high_stakes"]


@pytest.mark.parametrize("size", [(1024, 768), (892, 412), (1920, 1080), (2400, 1080)])
@pytest.mark.parametrize("screen", [None, "stats", "features", True])
def test_every_button_is_on_the_table_and_none_overlap(size, screen):
    store = MemoryStore()
    store.save({"bots": 4, "balance": 3_000_000, "best": 3_000_000})
    game = make_game(store=store)
    resize(game, *size)
    game.menu = screen or False
    area = pygame.Rect((0, 0), view.SIZE)
    shown = game.buttons()
    for button in shown:
        assert area.contains(button.rect), (button.name, button.rect, area)
    for number, one in enumerate(shown):
        for other in shown[number + 1 :]:
            overlap = one.rect.clip(other.rect)
            assert overlap.w * overlap.h == 0, (one.name, other.name)


@pytest.mark.parametrize("size", [(1024, 768), (892, 412)])
def test_the_hands_fit_on_the_felt_in_either_layout(size):
    store = MemoryStore()
    store.save({"bots": 4})
    game = make_game("10", "9", "8", "8", "8", "8", "8", "8", "8", "8", store=store)
    resize(game, *size)
    game.press("deal")
    game.animator.skip()
    felt = scene_module.RAIL.inflate(-66, -66)
    for card, pos, *_ in view.layout(game.table.round):
        spot = pygame.Rect(pos, view.CARD_SIZE)
        assert felt.collidepoint(spot.center), (card, spot, felt)
    for seat in game.table.round.seats:
        centre = view.SEAT_SPOTS[seat]
        assert felt.collidepoint(centre), (seat, centre)
    assert pygame.Rect(0, 0, *view.SIZE).contains(pygame.Rect(0, view.BAR_Y - 6, 1024, 64))


def test_the_full_screen_button_asks_the_page(monkeypatch):
    asked = []
    document = SimpleNamespace(
        fullscreenElement=None,
        documentElement=SimpleNamespace(requestFullscreen=lambda: asked.append("in")),
        exitFullscreen=lambda: asked.append("out"),
    )
    game = make_game()
    monkeypatch.setattr(game_module.sys, "platform", "emscripten")
    monkeypatch.setattr(platform, "window", SimpleNamespace(document=document), raising=False)
    game.press("settings")
    game.press("fullscreen")
    assert asked == ["in"]
    document.fullscreenElement = object()
    game.press("fullscreen")
    assert asked == ["in", "out"]


def test_the_how_to_play_page_opens_closes_and_is_remembered():
    store = MemoryStore()
    game = features_game(store)
    assert not game.table.help_seen
    click(game, "help")
    assert game.menu == "help" and game.table.help_seen and store.load()["help_seen"]
    assert {b.name for b in game.buttons()} == {"close"}
    for _ in range(3):
        game.update(0.1)
    click(game, "close")
    assert not game.menu
    key(game, pygame.K_F1)
    assert game.menu == "help"
    key(game, pygame.K_F1)  # The key that opened it closes it.
    assert not game.menu
    assert features_game(store).table.help_seen


def test_the_help_button_follows_its_feature():
    off = features_game(flags="-how_to_play")
    assert "help" not in {b.name for b in off.buttons()}
    key(off, pygame.K_F1)
    assert not off.menu


def test_the_table_rules_change_between_hands_and_are_saved():
    store = MemoryStore()
    game = features_game(store)
    assert game.table.rules.decks == 6 and not game.table.rules.hit_soft_17
    click(game, "settings")
    click(game, "rules")
    assert game.menu == "rules"
    click(game, "set_decks_1")  # Two decks.
    click(game, "set_soft17_1")
    click(game, "set_surrender_1")
    rules = game.table.rules
    assert (rules.decks, rules.hit_soft_17, rules.surrender) == (2, True, False)
    assert game.table.shoe.size == 104 and len(game.table.shoe.cards) == 104
    again = features_game(store)
    assert (again.table.rules.decks, again.table.rules.hit_soft_17) == (2, True)
    assert again.table.shoe.size == 104


def test_the_table_rules_wait_for_the_end_of_the_hand():
    game = features_game(stacked=["10", "9", "5", "8"])
    game.press("deal")
    game.press("settings")
    game.press("rules")
    assert not any(
        b.enabled
        for b in game.buttons()
        if b.name.startswith("set_") and not b.name.startswith("set_count_")
    )
    game.table.configure("decks", 2)
    assert game.table.rules.decks == 6


def test_the_rule_options_are_off_with_their_feature():
    store = MemoryStore()
    store.save({"decks": 2, "soft17": "hit", "surrender": False})
    game = features_game(store, flags="-rule_options")
    rules = game.table.rules
    assert (rules.decks, rules.hit_soft_17, rules.surrender) == (6, False, True)
    assert "rules" not in {b.name for b in view._menu_buttons(game.table, False)}
    game.press("settings")
    game.press("rules")
    assert game.menu is True  # Nothing opens.


def test_switching_the_rule_options_on_and_off_follows_at_once():
    store = MemoryStore()
    store.save({"decks": 2, "soft17": "hit"})
    game = features_game(store)
    assert game.table.rules.decks == 2
    game.set_flag("rule_options", False)
    assert game.table.rules.decks == 6 and game.table.shoe.size == 312
    game.set_flag("rule_options", True)
    assert game.table.rules.decks == 2 and game.table.rules.hit_soft_17


def test_the_felt_says_what_the_dealer_does_on_soft_17():
    from blackjack import scene

    plain = scene.printed_rules("betting", "neon", 1.0, False)
    soft = scene.printed_rules("betting", "neon", 1.0, True)
    assert plain is not soft and plain.get_size() == soft.get_size()
    assert rules_module.dealer_line(replace(RULES, hit_soft_17=True)) == "Dealer hits soft 17"
    assert rules_module.dealer_line(RULES) == "Dealer stands on all 17s"


def test_the_count_is_off_until_chosen_in_the_rules():
    game = features_game()
    assert not game.table.counting
    click(game, "settings")
    click(game, "rules")
    click(game, "set_count_1")
    assert game.table.counting and game.table.count == "show"


def test_the_count_can_be_changed_in_the_middle_of_a_hand():
    game = features_game(stacked=["10", "9", "5", "8"])
    game.press("deal")
    game.press("settings")
    game.press("rules")
    game.press("set_count_1")
    assert game.table.count == "show"


def test_the_shown_count_waits_for_the_cards_to_turn_over():
    game = features_game(stacked=["2", "K", "3", "4"])
    game.table.configure("count", "show")
    assert game.running_count() == 0
    game.press("deal")
    game.animator.update(0.0)
    assert game.running_count() == 0  # Nothing has landed yet.
    game.animator.skip()
    # 2 and 3 are low (+2), the king is -1, and the hole card is hidden.
    assert game.running_count() == 1


def test_the_hole_card_joins_the_count_when_it_turns_over():
    game = features_game(stacked=["2", "K", "3", "4", "5"])
    game.table.configure("count", "show")
    game.press("deal")
    game.animator.skip()
    before = game.running_count()
    game.press("stand")
    game.animator.skip()
    assert game.table.round.over
    # The hole card (a 4, +1) turned over and the dealer drew a 5; all of it is in the count.
    expected = sum(counting.value(card) for card in game.table.round.dealt)
    assert game.running_count() == expected and expected != before


def test_practice_keeps_the_players_count_and_scores_the_check():
    game = features_game(stacked=["2", "K", "3", "4"])
    game.table.configure("count", "practice")
    game.press("deal")
    game.animator.skip()
    game.press("count_plus")
    assert game.table.count_guess == 1
    game.press("count_check")
    assert game.table.last_check == (1, game.running_count())
    assert (game.table.count_checks, game.table.count_right) == (1, 1)
    game.press("count_minus")
    game.press("count_check")
    assert (game.table.count_checks, game.table.count_right) == (2, 1)
    assert game.table.last_check[0] == 0


def test_the_count_keys_do_nothing_without_practice():
    game = features_game()
    game.table.configure("count", "show")
    game.press("count_plus")
    game.press("count_check")
    assert game.table.count_guess == 0 and game.table.count_checks == 0


def test_the_count_starts_again_with_a_new_shoe():
    game = features_game(stacked=["2", "K", "3", "4"])
    game.table.configure("count", "show")
    game.press("deal")
    game.animator.skip()
    game.press("stand")
    game.animator.skip()
    game.table.count_guess = 3
    game.table.shoe.cut = len(game.table.shoe.cards)
    game.press("deal")
    assert game.table.count_base == 0 and game.table.count_guess == 0


def test_the_count_choice_and_the_score_are_saved():
    store = MemoryStore()
    game = features_game(store)
    game.table.configure("count", "practice")
    game.table.count_checks, game.table.count_right = 4, 3
    game.table.save()
    again = features_game(store)
    assert again.table.count == "practice"
    assert (again.table.count_checks, again.table.count_right) == (4, 3)


def test_the_count_is_hidden_when_the_feature_is_off():
    game = features_game(flags="-counting_practice")
    game.table.count = "practice"
    assert not game.table.counting
    assert not any(b.name.startswith("count_") for b in game.buttons())
    game.press("settings")
    game.press("rules")
    assert not any(b.name.startswith("set_count_") for b in game.buttons())


def daily_game(stacked=(), scores=None):
    from datetime import date

    store = MemoryStore()
    store.save({"daily_scores": scores or {}, "balance": 250_000})
    game = features_game(store, stacked=stacked)
    game.table.today = lambda: date(2026, 12, 27)
    return game


def test_the_daily_challenge_is_started_from_the_settings_and_left_again():
    game = daily_game()
    own = game.table.balance
    click(game, "settings")
    click(game, "daily")
    assert game.menu == "daily"
    click(game, "daily_play")
    assert not game.menu and game.table.daily and game.table.balance != own
    click(game, "settings")
    click(game, "daily")
    click(game, "daily_leave")
    assert game.table.daily is None and game.table.balance == own


def test_the_bankroll_panel_says_which_hand_of_the_challenge_it_is():
    game = daily_game()
    game.table.start_daily()
    game.sync()
    game.update(0.05)
    assert any(b.name == "deal" for b in game.buttons())
    game.table.daily.hands = 7
    assert game.table.daily.hand_number == 8


def test_a_finished_challenge_offers_its_result_in_place_of_a_deal():
    game = daily_game()
    game.table.start_daily()
    game.table.daily.hands = 19
    game.press("deal")
    game.animator.skip()
    while not game.table.round.over:
        game.press("stand")
        game.animator.skip()
    assert game.table.daily.finished
    assert not any(b.name == "deal" for b in game.buttons())
    click(game, "daily")
    assert game.menu == "daily"
    assert {"daily_leave", "daily_play"} <= {b.name for b in game.buttons() if b.enabled}
    click(game, "daily_play")  # Again, from the same shuffle.
    assert game.table.daily and not game.table.daily.finished and not game.table.daily.first


def test_the_daily_button_is_hidden_when_the_feature_is_off():
    game = features_game(flags="-daily_challenge")
    game.press("settings")
    assert not any(b.name == "daily" for b in game.buttons())


def test_the_daily_screen_is_drawn_in_both_shapes():
    for size in ((1024, 768), (892, 412)):
        game = daily_game(scores={"2026-12-26": 120000, "2026-12-25": 90000, "2026-12-24": 100000})
        game.window.size = size
        game.update(0.05)
        game.menu = "daily"
        game.update(0.05)
        game.table.start_daily()
        game.update(0.05)
        game.table.daily.finished, game.table.daily.final = True, 130000
        game.update(0.05)
        game.table.daily.first = False
        game.update(0.05)


def test_the_dealer_has_larger_layers_on_the_desktop_only(monkeypatch):
    make_game()
    desktop = avatars.layers(avatars.DEALER)[0].get_height()
    classic = avatars.layers(avatars.CLASSIC_DEALER)[0].get_height()
    avatars.layers.cache_clear()
    monkeypatch.setattr(avatars.sys, "platform", "emscripten")
    web = avatars.layers(avatars.DEALER)[0].get_height()
    avatars.layers.cache_clear()
    assert desktop == avatars.SOURCE_SIZE["dealer_hires"]
    assert web == classic == avatars.SOURCE_SIZE["dealer"]


def test_the_table_is_described_for_a_screen_reader_as_it_changes():
    game = features_game(stacked=["10", "9", "5", "8"])
    game.update(0.05)
    assert game.said.startswith("Place your bet.")
    game.press("chip5")
    game.update(0.05)
    assert game.said.endswith("bet $10.")
    game.press("deal")
    game.animator.skip()
    game.update(0.05)
    assert "Dealer shows 9 of spades" in game.said and "hard 15" in game.said
    game.press("stand")
    game.animator.skip()
    game.update(0.05)
    assert game.said.startswith("Dealer has")


def test_nothing_is_said_while_the_cards_move_or_without_the_feature():
    game = features_game(stacked=["10", "9", "5", "8"])
    game.update(0.05)
    before = game.said
    game.press("deal")
    game.update(0.0)
    assert game.animator.busy and game.said == before
    off = features_game(flags="-accessibility")
    off.update(0.05)
    assert off.said == ""


def test_a_menu_is_opened_by_keyboard_and_told_in_words():
    game = features_game()
    key(game, pygame.K_ESCAPE)
    assert game.menu is True and game.said.startswith("Settings open.")


def test_the_arrow_keys_and_enter_work_the_settings():
    game = features_game()
    key(game, pygame.K_ESCAPE)
    key(game, pygame.K_RIGHT)
    first = game.focus
    assert first and game.said
    key(game, pygame.K_RIGHT)
    assert game.focus != first
    key(game, pygame.K_LEFT)
    assert game.focus == first
    key(game, pygame.K_DOWN)
    assert game.focus != first
    key(game, pygame.K_UP)
    assert game.focus == first
    key(game, pygame.K_TAB)
    key(game, pygame.K_RETURN)  # Presses what the focus is on, and does not deal.
    assert game.table.round is None
    game.update(0.05)  # Drawn with its focus ring.
    key(game, pygame.K_ESCAPE)
    assert game.menu is False and game.focus is None


def test_enter_in_a_menu_chooses_the_focused_setting():
    game = features_game()
    key(game, pygame.K_ESCAPE)
    key(game, pygame.K_RETURN)  # Nothing is focused yet.
    for _ in range(40):  # The chosen setting can't be focused: bots start at 0 in tests.
        key(game, pygame.K_RIGHT)
        if game.focus == "set_bots_3":
            break
    assert game.focus == "set_bots_3"
    key(game, pygame.K_RETURN)
    assert game.table.bots == 3


def test_the_menu_keys_are_left_alone_without_the_feature():
    game = features_game(flags="-accessibility")
    key(game, pygame.K_ESCAPE)
    key(game, pygame.K_RIGHT)
    assert game.focus is None


def test_sound_has_levels_and_old_saves_keep_their_choice(tmp_path):
    muted, loud = MemoryStore(), MemoryStore()
    muted.save({"sound": False})
    loud.save({"sound": True})
    assert features_game(muted).table.sound == "off"
    assert features_game(loud).table.sound == "high"
    game = features_game()
    heard = []
    game.sounds["deal"] = SimpleNamespace(
        set_volume=lambda volume: heard.append(volume), play=lambda: heard.append("play")
    )
    for level, factor in (("low", 0.35), ("high", 1.0)):
        game.table.configure("sound", level)
        game.play("deal")
        assert heard[-2] == pytest.approx(0.6 * factor)
    game.table.configure("sound", "off")
    heard.clear()
    game.play("deal")
    assert heard == []
