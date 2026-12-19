"""Layout and drawing of the table."""

import math
from typing import NamedTuple

import pygame

from . import avatars, cardart, lights, scene, ui
from .hand import Hand
from .round import Phase, Result, explain
from .rules import SEATING, money
from .table import CHOICES
from .themes import THEMES

SIZE = (1024, 768)
CARD_SIZE = cardart.SIZE
MIDDLE = SIZE[0] // 2
DEALER_Y, PLAYER_Y = 160, 404
SHOE_POS = (848, 172)
BAR_Y = 702  # The row of controls under the table.
PLAY_WIDTH = 760  # Shared between split hands.
CROWDED_WIDTH = 344  # For all your cards, with computer players either side.
# Where each computer player's face is. Their cards sit above it.
SEAT_SPOTS = {
    "left_out": (130, 454),
    "left_in": (250, 532),
    "right_in": (774, 532),
    "right_out": (894, 454),
}
BOT_SCALE = 0.8
FAN_STEP, FAN_ANGLE = 26, 9.0  # Between a computer player's cards: sideways and turned.
HARD, SOFT = (255, 168, 66), (84, 208, 255)
WINS = (Result.BLACKJACK, Result.WIN, Result.DEALER_BUST)
MENU = pygame.Rect(202, 112, 620, 560)
MENU_ROWS = (
    ("bots", "Computer players", ("0", "1", "2", "3", "4")),
    ("speed", "Card speed", ("Slow", "Normal", "Fast")),
    ("theme", "Theme", tuple(theme.label for theme in THEMES.values())),
    ("lights", "Light show", ("On", "Off")),
    ("sound", "Sound", ("On", "Off")),
    ("coach", "Coach", ("Off", "On")),
)
MENU_TOP, MENU_GAP = 196, 52


class Button(NamedTuple):
    name: str
    rect: pygame.Rect
    label: str
    colour: tuple
    enabled: bool = True
    kind: str = "push"  # "push", "chip", "segment" or "gear".
    key: str = ""  # The keyboard shortcut shown on it.
    selected: bool = False


CHIP_KEYS = ("1", "2", "3")
ACTION_BUTTONS = (
    ("hit", "Hit", (214, 58, 68), "H"),
    ("stand", "Stand", (226, 156, 36), "S"),
    ("double", "Double", (22, 148, 164), "D"),
    ("split", "Split", (130, 88, 204), "P"),
    ("surrender", "Surrender", (146, 102, 72), "R"),
)
DEAL_BLUE, SLATE = (44, 112, 232), (84, 96, 122)


def _slot(n):
    """One of the five places for actions."""
    return pygame.Rect(212 + 122 * n, BAR_Y, 112, 52)


def _top_bar(table):
    idle = table.between_hands
    modes = [
        Button(
            f"mode_{mode}",
            pygame.Rect(x, 14, 94, 34),
            mode.title(),
            DEAL_BLUE,
            idle and table.mode != mode,
            "segment",
            selected=table.mode == mode,
        )
        for mode, x in (("simple", 764), ("betting", 858))
    ]
    gear = Button("settings", pygame.Rect(968, 14, 40, 34), "", SLATE, kind="gear")
    return modes + [gear]


def _menu_buttons(table, confirming):
    found = []
    for row, (setting, _, labels) in enumerate(MENU_ROWS):
        width = 56 if setting == "bots" else 96
        left = MENU.right - 34 - width * len(labels)
        for index, label in enumerate(labels):
            chosen = getattr(table, setting) == CHOICES[setting][index]
            rect = pygame.Rect(left + width * index, MENU_TOP + MENU_GAP * row, width, 36)
            found.append(
                Button(
                    f"set_{setting}_{index}",
                    rect,
                    label,
                    DEAL_BLUE,
                    not chosen,
                    "segment",
                    selected=chosen,
                )
            )
    y = MENU_TOP + MENU_GAP * len(MENU_ROWS)
    words = (
        "Press again to reset" if confirming else f"Reset to {money(table.rules.start_bankroll)}"
    )
    colour = (188, 52, 66) if confirming else SLATE
    reset = pygame.Rect(MENU.right - 34 - 224, y, 224, 34)
    found.append(Button("reset", reset, words, colour, table.between_hands))
    done = pygame.Rect(0, 0, 200, 46)
    done.midbottom = (MENU.centerx, MENU.bottom - 24)
    found.append(Button("close", done, "Done", DEAL_BLUE))
    return found


def buttons(table, removing=False, menu=False, confirming=False):
    """The buttons on screen. Only the enabled ones can be pressed. removing is the
    Shift key: the chips take their amount off the bet."""
    if menu:
        return _menu_buttons(table, confirming)
    return _play_buttons(table, removing) + _top_bar(table)


def _play_buttons(table, removing=False):
    if table.broke:
        return [Button("restart", pygame.Rect(392, BAR_Y, 240, 52), "Start over", DEAL_BLUE)]
    if table.between_hands and table.simple:
        return [Button("deal", pygame.Rect(412, BAR_Y, 200, 52), "Deal", DEAL_BLUE, key="Enter")]
    if table.between_hands:
        limit = min(table.balance, table.rules.max_bet)
        chips = [
            Button(
                f"chip{chip // 100}",
                pygame.Rect(244 + 78 * n, BAR_Y - 6, 64, 64),
                f"-{money(chip)}" if removing else money(chip),
                ui.CHIP_COLOURS[chip],
                table.bet >= chip if removing else table.bet + chip <= limit,
                "chip",
                CHIP_KEYS[n],
            )
            for n, chip in enumerate(table.rules.chips)
        ]
        return chips + [
            Button("clear", pygame.Rect(492, BAR_Y, 120, 52), "Clear", SLATE, table.bet > 0),
            Button(
                "deal",
                pygame.Rect(626, BAR_Y, 180, 52),
                "Deal",
                DEAL_BLUE,
                table.can_deal(),
                key="Enter",
            ),
        ]
    round_ = table.round
    if round_.phase is Phase.INSURANCE:
        cost = money(round_.hands[0].bet // 2)
        return [
            Button(
                "insure",
                pygame.Rect(302, BAR_Y, 200, 52),
                f"Insure {cost}",
                (22, 148, 164),
                key="Y",
            ),
            Button("decline", pygame.Rect(522, BAR_Y, 200, 52), "No thanks", DEAL_BLUE, key="N"),
        ]
    allowed = {action.value for action in round_.actions()}
    shown = ACTION_BUTTONS[:2] if table.simple else ACTION_BUTTONS
    left = 1.5 if table.simple else 0
    return [
        Button(name, _slot(n + left), label, colour, name in allowed, key=key)
        for n, (name, label, colour, key) in enumerate(shown)
    ]


def card_scale(hands, crowded=False):
    """Split hands shrink their cards when there is not room for them."""
    if hands == 1:
        return 1.0
    slot = (CROWDED_WIDTH if crowded else PLAY_WIDTH) / hands
    return min(1.0, (slot - 14) / (CARD_SIZE[0] + 30))


def card_positions(count, y, hands=1, index=0, crowded=False):
    """Where the cards of a hand go. Long and split hands overlap to stay on the felt."""
    scale = 1.0 if y == DEALER_Y else card_scale(hands, crowded)
    width = CARD_SIZE[0] * scale
    if hands == 1:
        room = 560 if y == DEALER_Y else CROWDED_WIDTH if crowded else 720
        step = min(width + 12, (room - width) / (count - 1)) if count > 1 else 0
        x = MIDDLE - (width + step * (count - 1)) / 2
    else:
        area = CROWDED_WIDTH if crowded else PLAY_WIDTH
        slot = area / hands
        step = 0
        if count > 1:
            step = max(14 * scale, min(36 * scale, (slot - 12 - width) / (count - 1)))
        total = width + step * (count - 1)
        left = MIDDLE - area / 2
        # A very long hand may outgrow its share, but never the whole area.
        x = min(max(left + slot * index + (slot - total) / 2, left), left + area - total)
    return [(x + step * n, y) for n in range(count)]


def seat_positions(seat, count):
    """Where a computer player's cards go: a fan above their face, the outer cards lower."""
    cx, cy = SEAT_SPOTS[seat]
    width, height = CARD_SIZE[0] * BOT_SCALE, CARD_SIZE[1] * BOT_SCALE
    step = min(FAN_STEP, 66 / (count - 1)) if count > 1 else 0
    spots = []
    for n in range(count):
        off = n - (count - 1) / 2
        spots.append((cx + off * step - width / 2, cy - 40 - height + (off * step) ** 2 / 190))
    return spots


def seat_angles(count):
    """How far each card in a fan is turned, in degrees anticlockwise."""
    step = min(FAN_ANGLE, 30 / (count - 1)) if count > 1 else 0
    return [((count - 1) / 2 - n) * step for n in range(count)]


def hand_centre(index, hands, crowded=False):
    if hands == 1:
        return MIDDLE
    area = CROWDED_WIDTH if crowded else PLAY_WIDTH
    return MIDDLE - area / 2 + area / hands * (index + 0.5)


def layout(round_):
    """Every card on the table as (card, position, face up, scale, angle)."""
    dealer = round_.dealer.cards
    placed = [
        (card, pos, n == 0 or round_.over, 1.0, 0.0)
        for n, (card, pos) in enumerate(
            zip(dealer, card_positions(len(dealer), DEALER_Y), strict=True)
        )
    ]
    crowded = bool(round_.others)
    count = len(round_.hands)
    for index, hand in enumerate(round_.hands):
        spots = card_positions(len(hand.cards), PLAYER_Y, count, index, crowded)
        scale = card_scale(count, crowded)
        placed += [
            (card, pos, True, scale, 0.0) for card, pos in zip(hand.cards, spots, strict=True)
        ]
    for seat, hand in zip(round_.seats, round_.others, strict=True):
        count = len(hand.cards)
        fan = zip(hand.cards, seat_positions(seat, count), seat_angles(count), strict=True)
        placed += [(card, pos, True, BOT_SCALE, angle) for card, pos, angle in fan]
    return placed


class Banner(NamedTuple):
    headline: str
    colour: tuple
    detail: str = ""
    y: int = 371


HEADLINES = {
    "win": ("YOU WIN", ui.GOOD),
    "loss": ("DEALER WINS", ui.BAD),
    "push": ("PUSH", ui.WHITE),
}


def banner(table):
    """The announcement in the middle of the table, or None."""
    round_ = table.round
    if table.broke:
        return Banner("OUT OF CHIPS", ui.BAD, "Start over with a fresh bankroll", 478)
    if round_ is None:
        if table.simple:
            return Banner("READY WHEN YOU ARE", ui.WHITE, "Closest to 21 wins. Press Deal.", 478)
        return Banner("PLACE YOUR BET", ui.WHITE, "Click chips to add, Shift-click to remove", 478)
    if round_.phase is Phase.INSURANCE:
        return Banner("DEALER SHOWS AN ACE", ui.GOLD, "Take insurance?")
    if not round_.over:
        return Banner("SHOE SHUFFLED", ui.MUTED) if table.shuffled else None

    headline, colour = HEADLINES[round_.outcome]
    details = []
    if len(round_.hands) == 1:
        hand = round_.hands[0]
        if hand.result is Result.BLACKJACK:
            headline, colour = "BLACKJACK!", ui.GOLD
        elif hand.result is Result.BUST:
            headline = "BUST"
        elif hand.result is Result.SURRENDER:
            headline = "SURRENDERED"
        reason = explain(hand, round_.dealer)
        if table.simple and hand.result is Result.BLACKJACK:
            reason = "Natural 21"
        details.append(reason)
    elif round_.outcome == "loss":
        headline = "YOU LOSE"
    if round_.insurance:
        details.append("Insurance pays 2:1" if round_.dealer.natural else "Insurance lost")
    if not round_.simple and round_.net:
        sign = "+" if round_.net > 0 else "-"
        details.insert(0, sign + money(abs(round_.net)))
    return Banner(headline, colour, "  ·  ".join(details))


def total_spans(hand, big=24, small=12):
    """A hand's total as coloured words and a large number."""
    if hand.natural:
        return [("BLACKJACK", small + 2, ui.GOLD)]
    if hand.bust:
        word, colour = "BUST", ui.BAD
    else:
        word, colour = ("SOFT", SOFT) if hand.soft else ("HARD", HARD)
    return [(word, small, colour), (str(hand.value), big, ui.WHITE)]


def _stacks(amount, chips):
    """(chip value, how many) to show for an amount of money."""
    stacks = []
    for chip in sorted(chips, reverse=True):
        count, amount = divmod(amount, chip)
        if count:
            stacks.append((chip, min(count, 8)))
    if amount:
        stacks.append((min(chips), 1))
    return stacks


class View:
    def __init__(self, screen):
        self.screen = screen
        self.time = 0.0
        self.hover = {}  # How far into its hover effect each button or card is.
        self.moods = {
            seat: avatars.Mood(number) for number, seat in enumerate(sorted(SEAT_SPOTS), 1)
        }
        self.dealer_mood = avatars.Mood(9, avatars.DEALER_IDLE)
        self.lights = lights.Lights()
        self.cheered = None  # The last round the lights reacted to.

    def _ease(self, key, on, dt):
        level = self.hover.get(key, 0.0)
        # With no time passing (tests, first frame) jump straight there.
        step = dt / 0.12 if dt else 1.0
        level = min(1.0, level + step) if on else max(0.0, level - step)
        self.hover[key] = level
        return level

    def draw(
        self,
        table,
        animator,
        hovered=None,
        advice=None,
        note="",
        dev=False,
        dt=0.0,
        mouse=None,
        held=False,
        menu=False,
        removing=False,
        confirming=False,
    ):
        """advice is the button the coach suggests, note its last correction."""
        self.time += dt
        busy = animator.busy
        news = None if busy else banner(table)
        self.lights.update(dt)
        self.screen.blit(scene.backdrop(SIZE, table.theme), (0, 0))
        self.dealer(table, animator)
        self.lights.rail(self.screen, table.theme, table.lights)
        # The printed rules make way for an announcement in the same place.
        if news is None or news.y >= PLAYER_Y:
            self.screen.blit(scene.printed_rules(SIZE, table.mode, table.theme), (0, 0))
        if table.lights:
            self.lights.felt(self.screen, table.theme)
        back = cardart.back()
        on_table = len(table.round.dealt) if table.round else 0
        used = max(0, table.shoe.size - len(table.shoe.cards) - on_table)
        scene.discards(self.screen, back, used, table.shoe.size)
        # Cards leave the shoe one at a time, as they are seen to be dealt.
        left = len(table.shoe.cards) + animator.waiting
        scene.shoe(self.screen, back, left, table.shoe.size, table.shoe.cut)
        if not table.simple:
            self.bets(table)
        if table.round:
            self.cards(table.round, animator, None if menu else mouse, dt)
            self.badges(table, animator)
        self.computer_players(table, animator)
        if table.lights:
            self.lights.air(self.screen, table.theme)
        self.cheer(table, busy)
        if table.lights:
            self.lights.shower(self.screen)
        if news:
            self.announce(news)
        self.top_bar(table.theme, note, dev)
        self.money(table, busy)
        # While the dealer plays out, show the finished hand's buttons, all greyed.
        waiting = busy and table.round is not None and table.round.over
        if waiting:
            shift = 1.5 if table.simple else 0
            for n, (_, label, colour, _) in enumerate(ACTION_BUTTONS[: 2 if table.simple else 5]):
                self.button(Button("", _slot(n + shift), label, colour, False), 0.0)
        in_play = {b.name for b in _play_buttons(table)}
        for button in buttons(table, removing):
            if waiting and button.name in in_play:
                continue
            on = button.name == hovered and not menu
            self.button(button, self._ease(button.name, on, dt), held and on)
            if button.name == advice and not busy:
                self.glow(button.rect.inflate(10, 10))
            if on and button.kind == "chip":
                words = "Release Shift to add" if removing else "Shift-click to remove"
                self.badge((button.rect.centerx, button.rect.y - 34), [[(words, 11, ui.WHITE)]])
        if menu:
            self.menu(table, hovered, confirming, dt, held)

    def cheer(self, table, busy):
        """Set the lights off once, when a finished round can be seen. A round that ends with
        the light show off is not celebrated later."""
        round_ = table.round
        if busy or round_ is None or not round_.over or round_ is self.cheered:
            return
        self.cheered = round_
        if not table.lights:
            return
        if round_.outcome == "win":
            blackjack = any(hand.result is Result.BLACKJACK for hand in round_.hands)
            colour = ui.GOLD if blackjack else ui.GOOD
            self.lights.cheer(table.theme, (MIDDLE, 420), colour, 170 if blackjack else 90)
        elif round_.outcome == "loss":
            self.lights.cheer(table.theme, (MIDDLE, 420), ui.BAD, 0)

    def menu(self, table, hovered, confirming, dt, held):
        dim = pygame.Surface(SIZE, pygame.SRCALPHA)
        dim.fill((4, 6, 10, 170))
        self.screen.blit(dim, (0, 0))
        self.screen.blit(ui.shadow(MENU.size, 24, 170, 22), (MENU.x - 22, MENU.y - 12))
        self.screen.blit(ui.panel(MENU.size, 24, (34, 42, 58), (14, 18, 28), (104, 120, 146)), MENU)
        ui.text(self.screen, "SETTINGS", 24, ui.WHITE, "Bold", midtop=(MENU.centerx, MENU.y + 22))
        choices = _menu_buttons(table, confirming)
        labels = [label for _, label, _ in MENU_ROWS] + ["Bankroll"]
        for row, label in enumerate(labels):
            y = MENU_TOP + MENU_GAP * row + 18
            ui.text(self.screen, label, 15, (206, 214, 228), midleft=(MENU.x + 34, y))
        for setting, _, _ in MENU_ROWS:
            options = [b.rect for b in choices if b.name.startswith(f"set_{setting}_")]
            track = options[0].unionall(options[1:]).inflate(6, 6)
            self.screen.blit(
                ui.panel(track.size, 21, (10, 13, 20), (18, 23, 33), (62, 74, 94)), track
            )
        for button in choices:
            on = button.name == hovered
            self.button(button, self._ease("menu " + button.name, on, dt), held and on)

    def dealer(self, table, animator):
        """Standing behind the rail, watching the shoe while dealing."""
        round_, expression, look = table.round, None, None
        if animator.busy:
            expression, look = "neutral", 1
        elif round_ and round_.over:
            expression, look = "smile", 0
            if round_.outcome == "win":
                expression = "surprised" if round_.dealer.bust else "neutral"
            elif round_.outcome == "push":
                expression = "neutral"
        pose = self.dealer_mood.update(self.time, expression, look)
        # The table hides everything below the edge of the rail.
        self.screen.set_clip((0, 0, SIZE[0], scene.RAIL.top + 3))
        avatars.draw_dealer(self.screen, MIDDLE, scene.RAIL.top + 9, pose)
        self.screen.set_clip(None)

    def computer_players(self, table, animator):
        round_ = table.round
        seats = round_.seats if round_ else SEATING[table.bots]
        for number, seat in enumerate(seats):
            persona, centre = avatars.PEOPLE[seat], SEAT_SPOTS[seat]
            mood, ring, expression = self.moods[seat], (210, 216, 226), None
            status = []
            if round_:
                hand = round_.others[number]
                if not all(animator.settled(card) for card in hand.cards):
                    expression, ring = "think", ui.GOLD
                else:
                    status = total_spans(hand, 20, 10)
                if round_.over and not animator.busy:
                    expression, ring, outcome = self.reaction(hand)
                    status = [(outcome, 12, ring), *total_spans(hand, 20, 10)[-1:]]
                    if status[-1][0] == "BLACKJACK":
                        status = [status[-1]]
            pose = mood.update(self.time, expression)
            avatars.draw(self.screen, persona, centre, pose, ring)
            lines = [[(persona.name, 13, ui.WHITE)]]
            if status:
                lines.append(status)
            self.badge((centre[0], centre[1] + 47), lines)

    @staticmethod
    def reaction(hand):
        """(expression, colour, word) for a computer player's finished hand."""
        if hand.result in WINS:
            return ("grin" if hand.result is Result.BLACKJACK else "smile"), ui.GOOD, "Won"
        if hand.result is Result.PUSH:
            return "neutral", (210, 216, 226), "Push"
        if hand.result is Result.BUST:
            return "surprised", ui.BAD, "Bust"
        if hand.result is Result.SURRENDER:
            return "think", ui.BAD, "Folded"
        return "frown", ui.BAD, "Lost"

    # The table

    def bets(self, table):
        round_ = table.round
        playing = round_ is not None and not round_.over
        split = round_ is not None and len(round_.hands) > 1
        chips = table.rules.chips
        if playing and split:
            count, crowded = len(round_.hands), bool(round_.others)
            for index, hand in enumerate(round_.hands):
                centre = (round(hand_centre(index, count, crowded)), 622)
                scene.bet_spot(self.screen, centre, index == round_.active, (96, 40))
                width = (CROWDED_WIDTH if crowded else PLAY_WIDTH) / count
                self.chip_stacks(hand.bet, chips, centre, min(width, 116))
            return
        # One spot: the bet in play, or the one waiting for the next deal.
        centre = (MIDDLE, 622 if split else 618)
        scene.bet_spot(self.screen, centre, playing, (158, 34 if split else 56))
        self.chip_stacks(round_.hands[0].bet if playing else table.bet, chips, centre)
        if playing and round_.insurance:
            self.chip_stacks(round_.insurance, chips, (MIDDLE + 116, 622))

    def chip_stacks(self, amount, chips, centre, width=300):
        stacks = _stacks(amount, chips)
        apart = min(48, (width - 44) / max(1, len(stacks) - 1))
        for column, (chip, count) in enumerate(stacks):
            colour = ui.CHIP_COLOURS[chip]
            x = centre[0] + (column - (len(stacks) - 1) / 2) * apart
            self.screen.blit(ui.shadow((42, 22), 11, 130, 5), (x - 23, centre[1] - 7))
            for n in range(count):
                image = ui.disc(44, colour, money(chip) if n == count - 1 else "")
                self.screen.blit(image, image.get_rect(midbottom=(x, centre[1] + 16 - n * 5)))

    def cards(self, round_, animator, mouse, dt):
        under_mouse = None
        if mouse and not animator.busy:
            for card in round_.dealt:  # The last one drawn is on top.
                look = animator.look(card)
                if look and look.face_up:
                    size = (CARD_SIZE[0] * look.scale, CARD_SIZE[1] * look.scale)
                    if pygame.Rect(look.pos, size).collidepoint(mouse):
                        under_mouse = id(card)
        # In deal order, so a card in flight passes over those already down.
        for card in round_.dealt:
            look = animator.look(card)
            if look is None:
                continue
            raised = self._ease(id(card), id(card) == under_mouse, dt)
            lift = look.lift * 30 + raised * 12
            shown, across = card if look.face_up else None, round(CARD_SIZE[0] * look.scale)
            image = cardart.sized(shown, across)
            width, height = image.get_size()
            wide = 1.0
            scale = 1 + lift / 260
            if 0 < look.turn < 1:
                wide = max(0.12, abs(math.cos(look.turn * math.pi)))
                image = cardart.turned(image, look.turn)
            if look.spin and wide == 1.0 and scale == 1:
                image = cardart.tilted(shown, across, look.spin)  # At rest in a fan.
            elif look.spin or scale != 1:
                image = pygame.transform.rotozoom(image, look.spin, scale)
            x, y = look.pos
            cast = ui.shadow((width, height), 9, 120, 9)
            if look.spin and wide == 1.0:
                cast = pygame.transform.rotate(cast, look.spin)
            if wide < 1:
                cast = pygame.transform.scale(
                    cast, (round(cast.get_width() * wide), cast.get_height())
                )
            under = (x + width / 2 + 3 + lift * 0.5, y + height / 2 + 6 + lift * 0.4)
            self.screen.blit(cast, cast.get_rect(center=under))
            self.screen.blit(image, image.get_rect(center=(x + width / 2, y + height / 2 - lift)))

    def badge(self, centre, lines, border=None):
        """A small dark label. Each line is a list of (words, size, colour), side by side."""
        rows = []
        for spans in lines:
            fonts = [ui.assets.font(size, "Bold") for _, size, _ in spans]
            widths = [font.size(span[0])[0] for font, span in zip(fonts, spans, strict=True)]
            rows.append((spans, fonts, widths, max(size for _, size, _ in spans) + 5))
        wide = max(sum(widths) + 6 * (len(widths) - 1) for _, _, widths, _ in rows)
        box = pygame.Rect(0, 0, wide + 24, sum(row[3] for row in rows) + 6)
        box.midtop = (round(centre[0]), round(centre[1]))
        image = ui.panel(box.size, 13, (26, 32, 44), (12, 15, 24), border or (84, 98, 120), 236)
        self.screen.blit(image, box)
        y = box.y + 3
        for spans, fonts, widths, height in rows:
            x = box.centerx - (sum(widths) + 6 * (len(widths) - 1)) / 2
            tallest = max(fonts, key=lambda font: font.get_ascent())
            base = y + height / 2 - tallest.get_height() / 2 + tallest.get_ascent()
            for (words, _, colour), font, width in zip(spans, fonts, widths, strict=True):
                self.screen.blit(font.render(words, True, colour), (x, base - font.get_ascent()))
                x += width + 6
            y += height

    def badges(self, table, animator):
        round_, busy = table.round, animator.busy
        dealer = round_.dealer_showing
        if round_.over and not busy:
            spans = [("Dealer", 13, ui.WHITE)] + total_spans(dealer)
        else:
            up = Hand(round_.dealer.cards[:1]).value
            spans = [("Dealer shows", 13, ui.WHITE), ("A" if up == 11 else str(up), 24, ui.WHITE)]
        if animator.settled(round_.dealer.cards[0]):  # Not before it can be seen.
            self.badge((MIDDLE, DEALER_Y + CARD_SIZE[1] + 6), [spans])
        if busy:
            return  # Don't give away a card that is still in the air.
        hands = round_.hands
        crowded = bool(round_.others)
        for index, hand in enumerate(hands):
            border = None
            if round_.over:
                won = hand.result in (Result.BLACKJACK, Result.WIN, Result.DEALER_BUST)
                border = ui.GOOD if won else ui.MUTED if hand.result is Result.PUSH else ui.BAD
            elif len(hands) > 1 and index == round_.active:
                border = ui.GOLD
            if len(hands) == 1:
                lines = [total_spans(hand, 26, 13)]
            elif crowded:  # Narrow: keep it short.
                lines = [total_spans(hand, 18, 10), [(money(hand.bet), 11, ui.MUTED)]]
            else:
                lines = [total_spans(hand, 22) + [(money(hand.bet), 12, ui.MUTED)]]
                if round_.over:
                    lines.append([(explain(hand, round_.dealer), 11, border)])
            below = PLAYER_Y + CARD_SIZE[1] * card_scale(len(hands), crowded) + 5
            self.badge((hand_centre(index, len(hands), crowded), below), lines, border)

    def announce(self, news):
        headline = ui.assets.font(30, "Bold").size(news.headline)[0]
        detail = ui.assets.font(15).size(news.detail)[0] if news.detail else 0
        box = pygame.Rect(0, 0, max(300, headline + 64, detail + 56), 70 if news.detail else 52)
        box.center = (MIDDLE, news.y)
        self.screen.blit(ui.shadow(box.size, 18, 140, 14), (box.x - 14, box.y - 8))
        self.screen.blit(
            ui.panel(box.size, 18, (30, 37, 52), (11, 14, 22), (110, 126, 150), 236), box
        )
        top = box.y + 25 if news.detail else box.centery + 1
        ui.text(self.screen, news.headline, 30, news.colour, "Bold", center=(MIDDLE, top))
        if news.detail:
            ui.text(self.screen, news.detail, 15, (206, 214, 228), center=(MIDDLE, box.bottom - 18))

    # The controls

    def top_bar(self, theme, note, dev):
        accent = THEMES[theme].accent
        pulse = 0.75 + 0.25 * math.sin(self.time * 1.6)
        halo = tuple(c // 8 * 8 for c in ui.mix(ui.BLACK, accent, 0.34 * pulse))
        lights.add(self.screen, lights.glow(260, 80, halo), (124, 32))
        logo = ui.text(
            self.screen, "BLACKJACK", 24, ui.WHITE, "Bold", shadow=True, midleft=(52, 31)
        )
        cardart.suit_shape(self.screen, "S", (32, 30), 22, ui.mix(accent, ui.WHITE, 0.25))
        if dev:
            ui.text(self.screen, "DEV: nothing is saved", 9, ui.BAD, topleft=(logo.x, 47))
        if note:
            ui.text(self.screen, note, 13, ui.AMBER, midleft=(24, 84))
        track = pygame.Rect(761, 11, 194, 40)
        self.screen.blit(ui.panel(track.size, 20, (10, 13, 20), (18, 23, 33), (62, 74, 94)), track)

    def money(self, table, busy):
        if table.simple:
            score = table.score
            if busy and table.round.over:  # Not counted until the cards are down.
                score = {**score, table.round.outcome: score[table.round.outcome] - 1}
            left = ("WINS  ·  LOSSES", f"{score['win']}  ·  {score['loss']}")
            right = ("PUSHES", str(score["push"]))
        else:
            balance = table.balance
            if busy and table.round.over:
                balance -= table.round.returned  # Not paid until the cards are down.
            bet = table.bet if table.between_hands else table.round.staked
            left, right = ("BANKROLL", money(balance)), ("BET", money(bet))
        for x, (label, value) in ((16, left), (828, right)):
            box = pygame.Rect(x, BAR_Y - 4, 180, 62)
            self.screen.blit(ui.panel(box.size, 14, (30, 37, 50), (19, 24, 34), (58, 70, 90)), box)
            ui.text(self.screen, label, 10, ui.MUTED, midtop=(box.centerx, box.y + 7))
            ui.text(self.screen, value, 22, ui.WHITE, "Bold", midtop=(box.centerx, box.y + 22))

    def glow(self, rect):
        pulse = 0.5 + 0.5 * math.sin(self.time * 4)
        for spread, alpha in ((8, 40), (4, 90), (0, 255)):
            area = rect.inflate(spread, spread)
            ring = pygame.Surface(area.size, pygame.SRCALPHA)
            strength = round(alpha * (0.65 + 0.35 * pulse))
            pygame.draw.rect(ring, (*ui.GOLD, strength), ring.get_rect(), 3, 16 + spread // 2)
            self.screen.blit(ring, area)

    def button(self, button, level, held=False):
        """level is how hovered the button is, 0 to 1."""
        level = round(level * 6) / 6  # A few steps, so the shapes can be cached.
        if button.kind == "chip":
            self.chip_button(button, level)
        elif button.kind == "segment":
            self.segment(button, level)
        elif button.kind == "gear":
            self.gear(button, level)
        else:
            self.push_button(button, level, held)

    def push_button(self, button, level, held):
        rect = button.rect
        if not button.enabled:
            flat = ui.panel(rect.size, 13, (38, 45, 58), (33, 39, 51), (52, 62, 80))
            self.screen.blit(flat, rect.move(0, 3))
            ui.text(
                self.screen,
                button.label,
                17,
                (98, 108, 126),
                center=(rect.centerx, rect.centery + 3),
            )
            return
        base = ui.mix(button.colour, ui.WHITE, level * 0.16)
        rise = 2 if held else -round(level * 4)
        self.screen.blit(
            ui.shadow(rect.size, 13, 90 + round(level * 70), 10), (rect.x - 10, rect.y - 2)
        )
        side = ui.mix(button.colour, ui.BLACK, 0.45)
        self.screen.blit(ui.panel(rect.size, 13, side, side), rect.move(0, 6))
        face = rect.move(0, rise)
        if level:  # A halo in the button's own colour.
            light = ui.mix(button.colour, ui.WHITE, 0.45)
            for spread, alpha in ((14, 36), (8, 70), (3, 150)):
                halo = ui.panel(
                    face.inflate(spread, spread).size,
                    13 + spread // 2,
                    light,
                    light,
                    alpha=round(alpha * level),
                )
                self.screen.blit(halo, halo.get_rect(center=face.center))
        top, bottom = ui.mix(base, ui.WHITE, 0.2), ui.mix(base, ui.BLACK, 0.12)
        self.screen.blit(ui.panel(rect.size, 13, top, bottom, ui.mix(base, ui.WHITE, 0.34)), face)
        ui.text(self.screen, button.label, 17, ui.WHITE, shadow=True, center=face.center)
        if button.key and len(button.key) == 1:
            cap = pygame.Rect(face.right - 21, face.y + 5, 16, 16)
            self.screen.blit(ui.panel(cap.size, 4, side, side, alpha=170), cap)
            ui.text(self.screen, button.key, 10, ui.WHITE, center=cap.center)

    def chip_button(self, button, level):
        rect = button.rect
        colour = button.colour if button.enabled else (52, 60, 74)
        level = level if button.enabled else 0.0
        centre = (rect.centerx, rect.centery - round(level * 7))
        cast = ui.shadow((rect.w - 8, rect.h - 8), 30, 120 - round(level * 40), 8)
        self.screen.blit(cast, cast.get_rect(center=(rect.centerx, rect.centery + 5 + level * 3)))
        if level:
            halo = pygame.Surface((82, 82), pygame.SRCALPHA)
            pygame.draw.circle(halo, (*ui.GOLD, round(230 * level)), (41, 41), 37, 3)
            self.screen.blit(halo, halo.get_rect(center=centre))
        image = ui.chip(32, colour)
        self.screen.blit(image, image.get_rect(center=centre))
        ink = ui.WHITE if button.enabled else (118, 128, 146)
        ui.text(self.screen, button.label, 13, ink, "Bold", shadow=True, center=centre)

    def segment(self, button, level):
        rect = button.rect
        if button.selected:
            blue = button.colour if not level else ui.mix(button.colour, ui.WHITE, 0.1)
            image = ui.panel(rect.size, 17, ui.mix(blue, ui.WHITE, 0.14), blue)
            self.screen.blit(image, rect)
        elif level:
            self.screen.blit(ui.panel(rect.size, 17, (52, 62, 84), (42, 50, 70)), rect)
        ink = ui.WHITE if button.selected else ui.mix(ui.MUTED, ui.WHITE, level)
        if not button.enabled and not button.selected:
            ink = (86, 96, 114)
        ui.text(self.screen, button.label, 14, ink, center=rect.center)

    def gear(self, button, level):
        rect = button.rect
        tone = ui.mix((24, 30, 43), (58, 70, 96), level)
        self.screen.blit(ui.panel(rect.size, 12, tone, tone, (62, 74, 94)), rect)
        x, y = rect.center
        for n in range(8):
            angle = n * math.tau / 8 + level * 0.6  # It turns a little under the mouse.
            end = (x + math.cos(angle) * 11, y + math.sin(angle) * 11)
            pygame.draw.line(self.screen, ui.WHITE, (x, y), end, 4)
        pygame.draw.circle(self.screen, ui.WHITE, (x, y), 8)
        pygame.draw.circle(self.screen, tone, (x, y), 3)
