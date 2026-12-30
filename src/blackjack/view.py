"""Layout and drawing of the table."""

import math
from typing import NamedTuple

import pygame

from . import avatars, cardart, counting, daily, lights, scene, ui
from . import layout as layout_module
from .flags import FLAGS
from .hand import Hand
from .round import Phase, Result, explain
from .rules import SEATING, STAKES, STAKES_BY_NAME, chip_label, money
from .table import CHOICES
from .themes import THEMES

# Where things go. These are the 4:3 layout's; use_layout() below swaps in the wide one's.
SIZE = layout_module.STANDARD.size
CARD_SIZE = cardart.SIZE
MIDDLE = SIZE[0] // 2
DEALER_Y, PLAYER_Y = 160, 404
SHOE_POS = (848, 172)
FACE_RATE = 30  # Faces move too little to need more, and each one costs a lot to draw.
SHOE_CENTRE, DISCARDS_CENTRE = (899, 222), (111, 222)  # Of the piles the shuffle moves between.
RIFFLE_CARDS, RIFFLE_GAP, RIFFLE_FLIGHT = (
    9,
    0.07,
    0.34,
)  # A card hops for this share of the shuffle.
RIFFLE_SCALE = 0.7
BAR_Y = 702  # The row of controls under the table.
BET_Y, BANNER_Y, RESULT_Y, CHEER_Y = 618, 478, 371, 420
DEALER_ZOOM, COMPACT = 1.0, False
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
MENU = pygame.Rect(202, 100, 620, 584)
CURRENT = layout_module.STANDARD
MENU_ROWS = (
    ("bots", "Computer players", ("0", "1", "2", "3", "4")),
    ("speed", "Card speed", ("Slow", "Normal", "Fast")),
    ("theme", "Theme", tuple(theme.label for theme in THEMES.values())),
    ("lights", "Light show", ("On", "Off")),
    ("motion", "Motion", ("Full", "Reduced")),
    ("sound", "Sound", ("Off", "Low", "Medium", "High")),
    ("coach", "Coach", ("Off", "On")),
)
MENU_TOP, MENU_GAP = 190, 46
STAKES_ROW = ("stakes", "Stakes", tuple(stakes.name for stakes in STAKES))


def menu_rows(table):
    """The settings with a row of choices each. The tables are there only when they are on."""
    return (*MENU_ROWS[:1], STAKES_ROW, *MENU_ROWS[1:]) if table.tables else MENU_ROWS


def wrap(words, limit):
    """words split into lines of at most limit characters, at spaces."""
    lines, line = [], ""
    for word in words.split():
        if line and len(line) + 1 + len(word) > limit:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return [*lines, line] if line else lines


def menu_gap(table):
    return 42 if table.tables else MENU_GAP  # One more row to fit.


def menu_cell(table, index):
    """Where row `index` of the settings goes: its label's left edge, the right edge of what it
    holds, and its top. A wide table has two columns."""
    if not COMPACT:
        return MENU.x + 34, MENU.right - 34, MENU_TOP + menu_gap(table) * index
    rows = len(menu_rows(table)) + 2  # And the bankroll and More.
    per = (rows + 1) // 2
    column, row = divmod(index, per)
    half = MENU.w // 2
    return (
        MENU.x + 34 + half * column,
        MENU.x + half * (column + 1) - 30,
        MENU.y + 84 + 48 * row,
    )


def segment_width(setting):
    if COMPACT:
        return 44 if setting == "bots" else 62 if setting == "stakes" else 78
    return 56 if setting == "bots" else 74 if setting == "stakes" else 96


def use_layout(chosen):
    """Lay the table out as `chosen` says. Drawing reads these every frame, so nothing else needs
    telling, except the caches of what was drawn for the old places (scene's own are cleared)."""
    global SIZE, MIDDLE, DEALER_Y, PLAYER_Y, SHOE_POS, SHOE_CENTRE, DISCARDS_CENTRE
    global BAR_Y, BET_Y, BANNER_Y, RESULT_Y, CHEER_Y, DEALER_ZOOM, COMPACT, BOT_SCALE
    global CARD_SIZE, CURRENT, MENU
    CURRENT = chosen
    SIZE = chosen.size
    MIDDLE = SIZE[0] // 2
    DEALER_Y, PLAYER_Y = chosen.dealer_y, chosen.player_y
    shelf = chosen.shelf_y
    SHOE_POS = (848, shelf - 4)
    SHOE_CENTRE, DISCARDS_CENTRE = (899, shelf + 46), (111, shelf + 46)
    BAR_Y, BET_Y = chosen.bar_y, chosen.bet_y
    BANNER_Y, RESULT_Y, CHEER_Y = chosen.banner_y, chosen.result_y, chosen.cheer_y
    DEALER_ZOOM, COMPACT = chosen.dealer_zoom, chosen.compact
    CARD_SIZE = (cardart.SIZE[0] * chosen.card_zoom, cardart.SIZE[1] * chosen.card_zoom)
    BOT_SCALE = chosen.bot_scale
    SEAT_SPOTS.update(chosen.seats)
    MENU = pygame.Rect(chosen.menu)
    scene.use_layout(chosen)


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
    found = modes + [gear]
    if table.flags["how_to_play"]:
        found.append(Button("help", pygame.Rect(716, 14, 40, 34), "?", SLATE, kind="icon"))
    if table.counting and table.count == "practice":
        found += [
            Button("count_minus", pygame.Rect(322, 16, 32, 32), "-", SLATE, kind="icon", key=""),
            Button("count_plus", pygame.Rect(404, 16, 32, 32), "+", SLATE, kind="icon", key=""),
            Button("count_check", pygame.Rect(446, 16, 72, 32), "Check", DEAL_BLUE, key=""),
        ]
    return found


def _menu_buttons(table, confirming):
    found = []
    rows = menu_rows(table)
    for row, (setting, _, labels) in enumerate(rows):
        _, right, top = menu_cell(table, row)
        width = segment_width(setting)
        left = right - width * len(labels)
        for index, label in enumerate(labels):
            chosen = getattr(table, setting) == CHOICES[setting][index]
            open_ = setting != "stakes" or (
                table.unlocked(label) and table.between_hands and not table.simple
            )
            rect = pygame.Rect(left + width * index, top, width, 36)
            found.append(
                Button(
                    f"set_{setting}_{index}",
                    rect,
                    label,
                    DEAL_BLUE,
                    not chosen and open_,
                    "segment",
                    selected=chosen,
                )
            )
    words = (
        "Press again to reset" if confirming else f"Reset to {money(table.rules.start_bankroll)}"
    )
    colour = (188, 52, 66) if confirming else SLATE
    _, right, top = menu_cell(table, len(rows))
    found.append(
        Button("reset", pygame.Rect(right - 224, top, 224, 34), words, colour, table.between_hands)
    )
    _, right, top = menu_cell(table, len(rows) + 1)
    more = [("stats", "Stats", 54), ("features", "Features", 80)]
    if table.flags["rule_options"]:
        more.append(("rules", "Rules", 56))
    if table.flags["daily_challenge"]:
        more.append(("daily", "Daily", 56))
    more.append(("fullscreen", "Fullscreen", 98))
    left = right - sum(width + 6 for *_, width in more) + 6
    for name, label, width in more:
        found.append(Button(name, pygame.Rect(left, top, width, 34), label, SLATE))
        left += width + 6
    return [*found, _done_button()]


RULE_ROWS = (
    ("decks", "Decks", ("1", "2", "4", "6", "8")),
    ("soft17", "Dealer on soft 17", ("Stands", "Hits")),
    ("surrender", "Surrender", ("Allowed", "No")),
)
COUNT_ROW = ("count", "Card counting", ("Off", "Show", "Practice"))


def rule_rows(table):
    return (*RULE_ROWS, COUNT_ROW) if table.flags["counting_practice"] else RULE_ROWS


def _rule_buttons(table):
    """Segments for each rule. They change between hands, because a new shoe is shuffled."""
    found = []
    for row, (setting, _, labels) in enumerate(rule_rows(table)):
        width = 64 if setting == "decks" else 100
        for index, label in enumerate(labels):
            chosen = getattr(table, setting) == CHOICES[setting][index]
            rect = pygame.Rect(
                MENU.right - 34 - width * (len(labels) - index), MENU.y + 104 + 62 * row, width, 36
            )
            found.append(
                Button(
                    f"set_{setting}_{index}",
                    rect,
                    label,
                    DEAL_BLUE,
                    not chosen and (table.between_hands or setting == "count"),
                    "segment",
                    selected=chosen,
                )
            )
    return [*found, _done_button()]


FEATURE_GAP = 58  # Between rows of the features screen (50 on a wide table).


def feature_gap():
    return 48 if COMPACT else FEATURE_GAP


def _feature_buttons(table):
    """An Off and an On for each feature. A feature named in the address can't be changed here,
    and the higher stakes only change between hands."""
    found = []
    for row, name in enumerate(FLAGS):
        pinned = name in table.flags.pinned
        free = not pinned and (name != "high_stakes" or table.between_hands)
        for value, label in enumerate(("Off", "On")):
            chosen = table.flags[name] == bool(value)
            rect = pygame.Rect(
                MENU.right - 34 - 80 * (2 - value), MENU.y + 100 + feature_gap() * row, 80, 36
            )
            found.append(
                Button(
                    f"flag_{name}_{value}",
                    rect,
                    label,
                    DEAL_BLUE,
                    free and not chosen,
                    "segment",
                    selected=chosen,
                )
            )
    return [*found, _done_button()]


def _stats_buttons(table, confirming=False):
    """Done, and under a record to clear, a button that asks twice."""
    found = [_done_button()]
    if table.record.hands:
        words = "Press again" if confirming else "Clear record"
        colour = (188, 52, 66) if confirming else SLATE
        clear = pygame.Rect(MENU.x + 24, MENU.bottom - 24 - 34, 172, 34)
        found.append(Button("clear_record", clear, words, colour))
    return found


def _done_button():
    done = pygame.Rect(0, 0, 200, 46)
    done.midbottom = (MENU.centerx, MENU.bottom - 24)
    return Button("close", done, "Done", DEAL_BLUE)


def buttons(table, removing=False, menu=False, confirming=False):
    """The buttons on screen. Only the enabled ones can be pressed. removing is the
    Shift key: the chips take their amount off the bet."""
    if menu == "stats":
        return _stats_buttons(table, confirming)
    if menu == "features":
        return _feature_buttons(table)
    if menu == "help":
        return [_done_button()]
    if menu == "rules":
        return _rule_buttons(table)
    if menu == "daily":
        return _daily_buttons(table)
    if menu:
        return _menu_buttons(table, confirming)
    return _play_buttons(table, removing) + _top_bar(table)


def _daily_buttons(table):
    """Start today's challenge, or leave the one being played. Only between hands."""
    run = table.daily
    width, gap, ready = 250, 14, table.between_hands
    low = MENU.bottom - 24 - 46 - gap - 46
    found = []
    if run is None or run.finished:
        words = "Play today's challenge" if run is None else "Play it again"
        found.append(Button("daily_play", _centred(width, low), words, DEAL_BLUE, ready))
    if run:
        words = "Back to my table" if run.finished else "Give up and leave"
        top = low - 46 - gap if run.finished else low
        found.append(Button("daily_leave", _centred(width, top), words, SLATE, ready))
    return [*found, _done_button()]


def _centred(width, top):
    rect = pygame.Rect(0, top, width, 46)
    rect.centerx = MENU.centerx
    return rect


def _play_buttons(table, removing=False):
    if table.daily and table.daily.finished and table.between_hands:
        return [Button("daily", pygame.Rect(392, BAR_Y, 240, 52), "See your result", DEAL_BLUE)]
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
                f"-{chip_label(chip)}" if removing else chip_label(chip),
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


HELP = (
    (
        "THE GOAL",
        "Get closer to 21 than the dealer without going over. Number cards count their number, "
        "face cards 10, and an Ace 1 or 11. An Ace and a ten-card as your first two cards is "
        "blackjack and pays 3 to 2.",
    ),
    (
        "THE TABLE",
        "Click chips to add them to your bet, Shift-click to take one off, then press Deal. "
        "Simple mode has no betting, only hit and stand. The dealer draws to 17; the table rules "
        "(Settings > Rules) say whether the dealer hits soft 17.",
    ),
    (
        "YOUR MOVES",
        "Hit takes a card. Stand keeps your hand. Double doubles your bet for one more card. "
        "Split makes a pair into two hands. Surrender gives up half your bet. Insurance is a "
        "side bet when the dealer shows an Ace.",
    ),
    (
        "KEYS",
        "H hit, S stand, D double, P split, R surrender, Y or N for insurance, 1 2 3 chips, "
        "Enter or Space deal, Backspace clear, M mode, C coach, T statistics, F full screen, "
        "? this page, Esc settings. Counting practice: + and - set your count, G checks it.",
    ),
    (
        "THE COACH",
        "Switch it on in Settings and it tells you whenever a move differs from basic strategy.",
    ),
)


class Banner(NamedTuple):
    headline: str
    colour: tuple
    detail: str = ""
    y: int | None = None  # None: where results go, RESULT_Y.


HEADLINES = {
    "win": ("YOU WIN", ui.GOOD),
    "loss": ("DEALER WINS", ui.BAD),
    "push": ("PUSH", ui.WHITE),
}


def banner(table):
    """The announcement in the middle of the table, or None."""
    round_ = table.round
    if table.broke:
        return Banner("OUT OF CHIPS", ui.BAD, "Start over with a fresh bankroll", BANNER_Y)
    if round_ is None:
        if table.simple:
            return Banner(
                "READY WHEN YOU ARE", ui.WHITE, "Closest to 21 wins. Press Deal.", BANNER_Y
            )
        return Banner(
            "PLACE YOUR BET", ui.WHITE, "Click chips to add, Shift-click to remove", BANNER_Y
        )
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


def statistic_tiles(stats, simple=False):
    """(label, value, colour) for each figure on the statistics screen. Simple play has no money."""
    rate = stats.win_rate
    sign = "+" if stats.net > 0 else ""
    if simple:
        return [
            ("HANDS", str(stats.hands), ui.WHITE),
            ("WON", str(stats.wins), ui.GOOD),
            ("LOST", str(stats.losses), ui.BAD),
            ("PUSHED", str(stats.pushes), ui.WHITE),
            ("WIN RATE", f"{rate:.0%}", ui.WHITE),
            ("BLACKJACKS", str(stats.blackjacks), ui.GOLD),
        ]
    return [
        ("HANDS", str(stats.hands), ui.WHITE),
        ("WON", str(stats.wins), ui.GOOD),
        ("LOST", str(stats.losses), ui.BAD),
        ("PUSHED", str(stats.pushes), ui.WHITE),
        ("WIN RATE", f"{rate:.0%}", ui.WHITE),
        ("BLACKJACKS", str(stats.blackjacks), ui.GOLD),
        ("BIGGEST WIN", money(stats.biggest_win), ui.GOOD if stats.biggest_win else ui.WHITE),
        (
            "NET RESULT",
            sign + money(stats.net),
            ui.GOOD if stats.net > 0 else ui.BAD if stats.net < 0 else ui.WHITE,
        ),
    ]


def shuffle_progress(done):
    """Eases in and out, 0 to 1."""
    return done * done * (3 - 2 * done)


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
    def __init__(self, canvas, modern=True):
        """modern: the portraits_v2 portraits, whose heads are always out of their frames."""
        self.canvas = canvas
        self.time = 0.0
        self.calm = False  # Reduced motion: no pulsing, drifting or fidgeting.
        self.lit = True  # Whether the lights are on: the setting, and the quality being kept up.
        self.face_rate = FACE_RATE
        self.face_time = {}  # Each face's own clock: it ticks at FACE_RATE, not every frame.
        self.face_due = {}
        self.warmed, self.warm_wait, self.warmed_scale = set(), 0.0, None  # Rooms already drawn.
        self.hover = {}  # How far into its hover effect each button or card is.
        self.moods = {
            seat: avatars.Mood(number) for number, seat in enumerate(sorted(SEAT_SPOTS), 1)
        }
        self.dealer_mood = avatars.Mood(9, avatars.DEALER_IDLE)
        self.use_portraits(modern)
        self.lights = lights.Lights()
        self.cheered = None  # The last round the lights reacted to.

    def new_layout(self):
        """The table moved. Pictures drawn for the old places are of no use."""
        self.lights.relayout()
        self.warmed, self.warmed_scale = set(), None

    def use_portraits(self, modern):
        """The new portraits, whose heads rest out of their frames, or the first ones."""
        self.people = avatars.PEOPLE if modern else avatars.CLASSIC_PEOPLE
        self.dealer_persona = avatars.DEALER if modern else avatars.CLASSIC_DEALER
        for mood in self.moods.values():
            mood.rest = avatars.OUT_AT_REST if modern else 0.0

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
        quality=None,
        focus=None,
        perf=None,
    ):
        """advice is the button the coach suggests, note its last correction."""
        self.time += dt
        self.calm = table.calm
        self.lit = table.light_show and (quality is None or quality.lights)
        self.face_rate = quality.face_rate if quality else FACE_RATE
        busy = animator.busy
        shuffling = animator.shuffling()
        news = (
            Banner("SHUFFLING", ui.MUTED)
            if shuffling is not None
            else None
            if busy
            else banner(table)
        )
        self.lights.update(dt)
        canvas = self.canvas
        canvas.blit(scene.backdrop(SIZE, table.theme, canvas.scale), (0, 0))
        self.dealer(table, animator)
        self.lights.rail(canvas, table.theme, self.lit)
        # The printed rules make way for an announcement in the same place.
        if news is None and COMPACT and table.round:
            pass  # No room for it between the hands.
        elif news is None or (news.y or RESULT_Y) >= PLAYER_Y:
            lettering = scene.printed_rules(
                table.mode, table.theme, canvas.scale, table.rules.hit_soft_17
            )
            canvas.blit(lettering, scene.LETTERING.topleft)
        if self.lit:
            self.lights.felt(canvas, table.theme)
        back = cardart.back(canvas.scale)
        on_table = len(table.round.dealt) if table.round else 0
        size = table.shoe.size
        if shuffling is None:
            used = max(0, size - len(table.shoe.cards) - on_table)
            # Cards leave the shoe one at a time, as they are seen to be dealt.
            left = len(table.shoe.cards) + animator.waiting
        else:  # The discards riffle back into the shoe, and the counts follow.
            moved = round((size - table.shuffled_from) * shuffle_progress(shuffling))
            used, left = size - table.shuffled_from - moved, table.shuffled_from + moved
        scene.discards(canvas, back, used, size)
        scene.shoe(canvas, back, left, size, table.shoe.cut)
        if shuffling is not None:
            self.riffle(shuffling)
        if not table.simple:
            self.bets(table)
        if table.round:
            self.cards(table.round, animator, None if menu else mouse, dt)
            self.badges(table, animator)
        self.computer_players(table, animator)
        if self.lit:
            self.lights.air(canvas, table.theme)
        self.cheer(table, busy)
        if self.lit:
            self.lights.shower(canvas)
        if news:
            self.announce(news)
        count = None
        if table.counting:
            running = counting.running_count(table.count_base, table.round, animator.seen)
            left = len(table.shoe.cards) + animator.waiting
            count = (running, counting.true_count(running, left), left)
        self.top_bar(table.theme, note, dev, table, count, perf=perf)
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
            if button.name == "help" and not table.help_seen and not menu:
                self.glow(button.rect.inflate(10, 10))  # Until it has been opened once.
            if on and button.kind == "chip":
                words = "Release Shift to add" if removing else "Shift-click to remove"
                self.badge((button.rect.centerx, button.rect.y - 34), [[(words, 11, ui.WHITE)]])
        if menu == "stats":
            self.statistics(table, hovered, dt, held, confirming)
        elif menu == "features":
            self.features(table, hovered, dt, held)
        elif menu == "help":
            self.how_to_play(hovered, dt, held)
        elif menu == "rules":
            self.rules_screen(table, hovered, dt, held)
        elif menu == "daily":
            self.daily_screen(table, hovered, dt, held)
        elif menu:
            self.menu(table, hovered, confirming, dt, held)
            self.warm(dt)
        if focus and menu:  # The button the keyboard is on.
            for button in buttons(table, removing, menu, confirming):
                if button.name == focus:
                    self.glow(button.rect.inflate(10, 10))

    def cheer(self, table, busy):
        """Set the lights off once, when a finished round can be seen. A round that ends with
        the light show off is not celebrated later."""
        round_ = table.round
        if busy or round_ is None or not round_.over or round_ is self.cheered:
            return
        self.cheered = round_
        if not self.lit:
            return
        if round_.outcome == "win":
            blackjack = any(hand.result is Result.BLACKJACK for hand in round_.hands)
            colour = ui.GOLD if blackjack else ui.GOOD
            self.lights.cheer(table.theme, (MIDDLE, CHEER_Y), colour, 170 if blackjack else 90)
        elif round_.outcome == "loss":
            self.lights.cheer(table.theme, (MIDDLE, CHEER_Y), ui.BAD, 0)

    def menu(self, table, hovered, confirming, dt, held):
        canvas = self.canvas
        dim = pygame.Surface(canvas.area.size, pygame.SRCALPHA)
        dim.fill((4, 6, 10, 170))
        canvas.blit(dim, (0, 0))
        canvas.shadow(MENU.move(0, 10), 24, 170, 22)
        canvas.panel(MENU, 24, (34, 42, 58), (14, 18, 28), (104, 120, 146))
        canvas.text("SETTINGS", 24, ui.WHITE, "Bold", midtop=(MENU.centerx, MENU.y + 22))
        choices = _menu_buttons(table, confirming)
        rows = menu_rows(table)
        labels = [label for _, label, _ in rows] + ["Bankroll", "More"]
        for row, label in enumerate(labels):
            left, _, top = menu_cell(table, row)
            canvas.text(label, 15, (206, 214, 228), midleft=(left, top + 18))
        if table.tables:  # Say what opens the next table.
            row = [name for name, _, _ in rows].index("stakes")
            ahead = next((n for n in STAKES if not table.unlocked(n.name)), None)
            if ahead:
                words = f"{ahead.name} opens at {money(ahead.unlock)}"
                left, _, top = menu_cell(table, row)
                canvas.text(words, 11, ui.MUTED, midleft=(left, top + 34))
        for setting, _, _ in rows:
            options = [b.rect for b in choices if b.name.startswith(f"set_{setting}_")]
            track = options[0].unionall(options[1:]).inflate(6, 6)
            canvas.panel(track, 21, (10, 13, 20), (18, 23, 33), (62, 74, 94))
        for button in choices:
            on = button.name == hovered
            self.button(button, self._ease("menu " + button.name, on, dt), held and on)

    def rules_screen(self, table, hovered, dt, held):
        canvas = self.canvas
        dim = pygame.Surface(canvas.area.size, pygame.SRCALPHA)
        dim.fill((4, 6, 10, 170))
        canvas.blit(dim, (0, 0))
        canvas.shadow(MENU.move(0, 10), 24, 170, 22)
        canvas.panel(MENU, 24, (34, 42, 58), (14, 18, 28), (104, 120, 146))
        canvas.text("RULES", 24, ui.WHITE, "Bold", midtop=(MENU.centerx, MENU.y + 22))
        words = (
            "Rules change between hands. A new shoe is shuffled when the decks change."
            if table.between_hands
            else "Finish the hand to change the rules."
        )
        canvas.text(words, 12, ui.MUTED, midtop=(MENU.centerx, MENU.y + 54))
        choices = _rule_buttons(table)
        rows = rule_rows(table)
        for row, (_, label, _) in enumerate(rows):
            canvas.text(
                label, 15, (206, 214, 228), midleft=(MENU.x + 34, MENU.y + 104 + 62 * row + 18)
            )
        for setting, _, _ in rows:
            options = [b.rect for b in choices if b.name.startswith(f"set_{setting}_")]
            track = options[0].unionall(options[1:]).inflate(6, 6)
            canvas.panel(track, 21, (10, 13, 20), (18, 23, 33), (62, 74, 94))
        notes = (
            "The coach follows these rules. Its advice is worked out for 4 to 8 decks, so with 1 "
            "or 2 decks a few plays can differ. Blackjack pays 3 to 2 and insurance 2 to 1 "
            "whatever you choose."
        )
        for line, text in enumerate(wrap(notes, 80 if COMPACT else 64)):
            canvas.text(
                text,
                12,
                ui.MUTED,
                topleft=(MENU.x + 34, MENU.y + 104 + 62 * len(rows) + 16 + 17 * line),
            )
        for button in choices:
            on = button.name == hovered
            self.button(button, self._ease("menu " + button.name, on, dt), held and on)

    def daily_screen(self, table, hovered, dt, held):
        canvas = self.canvas
        dim = pygame.Surface(canvas.area.size, pygame.SRCALPHA)
        dim.fill((4, 6, 10, 170))
        canvas.blit(dim, (0, 0))
        canvas.shadow(MENU.move(0, 10), 24, 170, 22)
        canvas.panel(MENU, 24, (34, 42, 58), (14, 18, 28), (104, 120, 146))
        canvas.text("DAILY CHALLENGE", 24, ui.WHITE, "Bold", midtop=(MENU.centerx, MENU.y + 22))
        today = table.today()
        canvas.text(
            f"{today:%A} {today.day} {today:%B %Y}",
            13,
            ui.MUTED,
            midtop=(MENU.centerx, MENU.y + 54),
        )
        rules = (
            f"{daily.HANDS} hands from {money(daily.BANKROLL)} on a shoe shuffled the same for "
            "everyone today. Standard rules, no computer players. Only your first try of the day "
            "counts."
        )
        for line, text in enumerate(wrap(rules, 80 if COMPACT else 62)):
            canvas.text(text, 12, (206, 214, 228), midtop=(MENU.centerx, MENU.y + 82 + 17 * line))
        run = table.daily
        if run and run.finished:
            gain = run.final - daily.BANKROLL
            words = f"{money(run.final)}  ({'+' if gain >= 0 else '-'}{money(abs(gain))})"
            colour = ui.GOOD if gain > 0 else ui.BAD if gain < 0 else ui.WHITE
            heading = "YOUR RESULT" if run.first else "THIS TRY (NOT RECORDED)"
            canvas.text(heading, 10, ui.MUTED, "Bold", midtop=(MENU.centerx, MENU.y + 160))
            canvas.text(words, 26, colour, "Bold", midtop=(MENU.centerx, MENU.y + 176))
        elif run:
            heading = f"HAND {run.hand_number} OF {daily.HANDS}"
            canvas.text(heading, 10, ui.MUTED, "Bold", midtop=(MENU.centerx, MENU.y + 160))
            canvas.text(
                money(table.balance), 26, ui.WHITE, "Bold", midtop=(MENU.centerx, MENU.y + 176)
            )
        else:
            score = table.daily_scores.get(today.isoformat())
            canvas.text("TODAY", 10, ui.MUTED, "Bold", midtop=(MENU.centerx, MENU.y + 160))
            words = "Not played yet" if score is None else money(score)
            canvas.text(words, 26, ui.WHITE, "Bold", midtop=(MENU.centerx, MENU.y + 176))
        streak = daily.streak(table.daily_scores, today)
        canvas.text(
            f"Streak: {streak} day{'s' if streak != 1 else ''}",
            13,
            ui.GOLD if streak else ui.MUTED,
            "Bold",
            midtop=(MENU.centerx, MENU.y + 216),
        )
        days = daily.recent(table.daily_scores, today)
        width = (MENU.width - 68) // len(days)
        for n, (day, score) in enumerate(days):
            x = MENU.x + 34 + width * n + width // 2
            canvas.text(f"{day:%a}", 11, ui.MUTED, "Bold", midtop=(x, MENU.y + 246))
            if score is None:
                canvas.text("-", 13, ui.MUTED, midtop=(x, MENU.y + 264))
                continue
            colour = (
                ui.GOOD
                if score > daily.BANKROLL
                else ui.BAD
                if score < daily.BANKROLL
                else ui.WHITE
            )
            canvas.text(money(score), 13, colour, "Bold", midtop=(x, MENU.y + 264))
        for button in _daily_buttons(table):
            on = button.name == hovered
            self.button(button, self._ease("menu " + button.name, on, dt), held and on)

    def how_to_play(self, hovered, dt, held):
        canvas = self.canvas
        dim = pygame.Surface(canvas.area.size, pygame.SRCALPHA)
        dim.fill((4, 6, 10, 170))
        canvas.blit(dim, (0, 0))
        canvas.shadow(MENU.move(0, 10), 24, 170, 22)
        canvas.panel(MENU, 24, (34, 42, 58), (14, 18, 28), (104, 120, 146))
        canvas.text("HOW TO PLAY", 24, ui.WHITE, "Bold", midtop=(MENU.centerx, MENU.y + 22))
        columns = 2 if COMPACT else 1
        width = (MENU.w - 68 - 40 * (columns - 1)) // columns
        limit = width // 7  # Characters of 13 point text that fit.
        tops = [MENU.y + 70] * columns
        for number, (heading, words) in enumerate(HELP):
            column = number * columns // len(HELP)
            left = MENU.x + 34 + column * (width + 40)
            canvas.text(heading, 12, ui.GOLD, "Bold", topleft=(left, tops[column]))
            tops[column] += 20
            for line in wrap(words, limit):
                canvas.text(line, 13, (206, 214, 228), topleft=(left, tops[column]))
                tops[column] += 18
            tops[column] += 10
        for button in (_done_button(),):
            on = button.name == hovered
            self.button(button, self._ease("menu " + button.name, on, dt), held and on)

    def features(self, table, hovered, dt, held):
        """New things to try. Each can be switched on or off, and the choice is kept."""
        canvas = self.canvas
        dim = pygame.Surface(canvas.area.size, pygame.SRCALPHA)
        dim.fill((4, 6, 10, 170))
        canvas.blit(dim, (0, 0))
        canvas.shadow(MENU.move(0, 10), 24, 170, 22)
        canvas.panel(MENU, 24, (34, 42, 58), (14, 18, 28), (104, 120, 146))
        canvas.text("FEATURES", 24, ui.WHITE, "Bold", midtop=(MENU.centerx, MENU.y + 22))
        canvas.text(
            "Switch things on or off. Your choices are kept on this device.",
            12,
            ui.MUTED,
            midtop=(MENU.centerx, MENU.y + 54),
        )
        for row, (name, flag) in enumerate(FLAGS.items()):
            top = MENU.y + 100 + feature_gap() * row
            canvas.text(flag.title or name, 15, (206, 214, 228), midleft=(MENU.x + 34, top + 10))
            note = flag.summary
            if name in table.flags.pinned:
                note = "Set by the address or command line"
            elif name == "high_stakes" and not table.between_hands:
                note = "Change it between hands"
            for line, words in enumerate(wrap(note, 90 if COMPACT else 46)):
                canvas.text(words, 11, ui.MUTED, midleft=(MENU.x + 34, top + 28 + 14 * line))
        choices = _feature_buttons(table)
        for row in range(len(FLAGS)):
            pair = [b.rect for b in choices if b.name.startswith(f"flag_{list(FLAGS)[row]}_")]
            track = pair[0].union(pair[1]).inflate(6, 6)
            canvas.panel(track, 21, (10, 13, 20), (18, 23, 33), (62, 74, 94))
        for button in choices:
            on = button.name == hovered
            self.button(button, self._ease("menu " + button.name, on, dt), held and on)

    def statistics(self, table, hovered, dt, held, confirming=False):
        """The player's record in the mode being played: counts, and in betting the bankroll
        hand by hand."""
        canvas, stats, accent = self.canvas, table.record, THEMES[table.theme].accent
        dim = pygame.Surface(canvas.area.size, pygame.SRCALPHA)
        dim.fill((4, 6, 10, 170))
        canvas.blit(dim, (0, 0))
        canvas.shadow(MENU.move(0, 10), 24, 170, 22)
        canvas.panel(MENU, 24, (34, 42, 58), (14, 18, 28), (104, 120, 146))
        canvas.text("STATISTICS", 24, ui.WHITE, "Bold", midtop=(MENU.centerx, MENU.y + 22))
        inset = MENU.x + 34 + (MENU.w - 620) // 2  # The content is 552 wide, in a wider panel too.
        where = "Simple mode" if table.simple else "Betting mode, saved with your bankroll"
        canvas.text(where, 12, ui.MUTED, midtop=(MENU.centerx, MENU.y + 54))
        if not stats.hands:
            canvas.text(
                "No hands yet", 20, ui.WHITE, "Bold", center=(MENU.centerx, MENU.centery - 24)
            )
            canvas.text(
                f"Play a hand in {'simple' if table.simple else 'betting'} mode and your record builds here.",
                14,
                ui.MUTED,
                center=(MENU.centerx, MENU.centery + 10),
            )
        else:
            for number, (label, value, colour) in enumerate(statistic_tiles(stats, table.simple)):
                column, row = number % 4, number // 4
                tile = pygame.Rect(inset + column * 142, MENU.y + 90 + row * 78, 126, 62)
                canvas.panel(tile, 14, (30, 37, 50), (19, 24, 34), (58, 70, 90))
                canvas.text(label, 10, ui.MUTED, midtop=(tile.centerx, tile.y + 8))
                canvas.text(value, 20, colour, "Bold", midtop=(tile.centerx, tile.y + 26))
            if not table.simple:
                area = pygame.Rect(inset, MENU.y + 276, 552, 170)
                self.chart(stats, table.rules.start_bankroll, accent, area)
        for button in _stats_buttons(table, confirming):
            on = button.name == hovered
            self.button(button, self._ease("menu " + button.name, on, dt), held and on)

    def chart(self, stats, start, accent, area):
        """The bankroll after each hand as a line, with its low, high and latest values named."""
        canvas, history = self.canvas, stats.history
        canvas.text("BANKROLL, HAND BY HAND", 10, ui.MUTED, topleft=(area.x, area.y))
        plot = pygame.Rect(area.x + 70, area.y + 26, area.w - 150, area.h - 36)
        canvas.panel(plot.inflate(16, 16), 10, (10, 13, 20), (18, 23, 33), (62, 74, 94))
        low, high = min(*history, start), max(*history, start)
        span = max(high - low, 1)

        def point(index, value):
            x = plot.x + plot.w * index / max(len(history) - 1, 1)
            return (x, plot.bottom - plot.h * (value - low) / span)

        level = point(0, start)[1]  # Where the player began, to see ahead or behind at a glance.
        canvas.line((84, 98, 120), (plot.x, level), (plot.right, level), 1)
        canvas.text(f"{money(start)} start", 10, ui.MUTED, midleft=(plot.right + 14, level))
        points = [point(index, value) for index, value in enumerate(history)]
        canvas.lines(accent, False, points, 3)
        end = points[-1]
        canvas.circle(ui.WHITE, end, 5)
        canvas.text(
            money(history[-1]),
            13,
            ui.WHITE,
            "Bold",
            midleft=(end[0] + 12, min(max(end[1], plot.y + 6), plot.bottom - 6)),
        )
        canvas.text(f"high {money(high)}", 10, ui.GOOD, midright=(plot.x - 14, plot.y))
        canvas.text(f"low {money(low)}", 10, ui.BAD, midright=(plot.x - 14, plot.bottom))

    def warm(self, dt):
        """While the settings are open, draw the other themes' rooms, one every so often. Each
        takes a quarter of a second, which a player choosing a theme would see as a freeze."""
        self.warm_wait -= dt
        if self.warm_wait > 0:
            return
        scale = self.canvas.scale
        if self.warmed_scale != scale:
            self.warmed, self.warmed_scale = set(), scale
        for theme in THEMES:
            if theme not in self.warmed:
                self.warmed.add(theme)
                scene.backdrop(SIZE, theme, scale)
                self.warm_wait = 0.4
                return

    def face_clock(self, who):
        """The time a face is drawn at. It advances FACE_RATE times a second, and the faces take
        turns, so that each frame redraws about half of them and none is much slower than the
        rest."""
        if who not in self.face_due:
            self.face_time[who] = self.time
            self.face_due[who] = self.time + (len(self.face_due) % 2) / (2 * self.face_rate)
        if self.time >= self.face_due[who]:
            self.face_time[who] = self.time
            self.face_due[who] = max(self.face_due[who] + 1 / self.face_rate, self.time)
        return self.face_time[who]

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
        pose = self.dealer_mood.update(self.face_clock("dealer"), expression, look, self.calm)
        # The table hides everything below the edge of the rail.
        self.canvas.clip((0, 0, SIZE[0], scene.RAIL.top + 3))
        avatars.draw_dealer(
            self.canvas, MIDDLE, scene.RAIL.top + 9, pose, self.dealer_persona, DEALER_ZOOM
        )
        self.canvas.clip()

    def computer_players(self, table, animator):
        round_ = table.round
        seats = round_.seats if round_ else SEATING[table.bots]
        for number, seat in enumerate(seats):
            persona, centre = self.people[seat], SEAT_SPOTS[seat]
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
            pose = mood.update(self.face_clock(seat), expression, calm=self.calm)
            avatars.draw(self.canvas, persona, centre, pose, ring)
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
                centre = (round(hand_centre(index, count, crowded)), BET_Y + 4)
                scene.bet_spot(self.canvas, centre, index == round_.active, (96, 40))
                width = (CROWDED_WIDTH if crowded else PLAY_WIDTH) / count
                self.chip_stacks(hand.bet, chips, centre, min(width, 116))
            return
        # One spot: the bet in play, or the one waiting for the next deal.
        centre = (MIDDLE, BET_Y + 4 if split else BET_Y)
        size = (158, 34 if split else 38 if COMPACT else 56)
        scene.bet_spot(self.canvas, centre, playing, size)
        self.chip_stacks(round_.hands[0].bet if playing else table.bet, chips, centre)
        if playing and round_.insurance:
            self.chip_stacks(round_.insurance, chips, (MIDDLE + 116, BET_Y + 4))

    def chip_stacks(self, amount, chips, centre, width=300):
        stacks = _stacks(amount, chips)
        apart = min(48, (width - 44) / max(1, len(stacks) - 1))
        for column, (chip, count) in enumerate(stacks):
            colour = ui.CHIP_COLOURS[chip]
            x = centre[0] + (column - (len(stacks) - 1) / 2) * apart
            self.canvas.shadow((x - 18, centre[1] - 2, 42, 22), 11, 130, 5)
            for n in range(count):
                label = chip_label(chip) if n == count - 1 else ""
                image = ui.disc(self.canvas.px(44), colour, label)
                self.canvas.place(image, midbottom=(x, centre[1] + 16 - n * 5))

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
            canvas, zoom = self.canvas, self.canvas.scale
            shown, across = card if look.face_up else None, round(CARD_SIZE[0] * look.scale)
            image = cardart.sized(shown, across, zoom)
            width, height = across, round(across * CARD_SIZE[1] / CARD_SIZE[0])
            flat = image.get_size()
            wide = 1.0
            scale = 1 + lift / 260
            if 0 < look.turn < 1:
                wide = max(0.12, abs(math.cos(look.turn * math.pi)))
                image = cardart.turned(image, look.turn)
            if look.spin and wide == 1.0 and scale == 1:
                image = cardart.tilted(shown, across, look.spin, zoom)  # At rest in a fan.
            elif look.spin or scale != 1:
                image = pygame.transform.rotozoom(image, look.spin, scale)
            x, y = look.pos
            cast = ui.shadow(flat, canvas.px(9), 120, canvas.px(9), max(2, canvas.px(7)))
            if look.spin and wide == 1.0:
                cast = pygame.transform.rotate(cast, look.spin)
            if wide < 1:
                cast = pygame.transform.scale(
                    cast, (round(cast.get_width() * wide), cast.get_height())
                )
            under = (x + width / 2 + 3 + lift * 0.5, y + height / 2 + 6 + lift * 0.4)
            canvas.place(cast, center=under)
            canvas.place(image, center=(x + width / 2, y + height / 2 - lift))

    def riffle(self, done):
        """Cards hopping from the discards to the shoe, one after another, over the shuffle."""
        canvas, zoom = self.canvas, self.canvas.scale
        across = round(CARD_SIZE[0] * RIFFLE_SCALE)
        for number in range(RIFFLE_CARDS):
            left = (done - number * RIFFLE_GAP) / RIFFLE_FLIGHT
            if not 0 < left < 1:
                continue
            x = DISCARDS_CENTRE[0] + (SHOE_CENTRE[0] - DISCARDS_CENTRE[0]) * shuffle_progress(left)
            lift = math.sin(math.pi * left) * 34
            y = DISCARDS_CENTRE[1] - lift + (number % 3 - 1) * 4
            spin = (number % 2 * 2 - 1) * 18 * math.sin(math.pi * left)
            canvas.place(cardart.tilted(None, across, round(spin / 3) * 3, zoom), center=(x, y))

    def badge(self, centre, lines, border=None):
        """A small dark label. Each line is a list of (words, size, colour), side by side."""
        canvas = self.canvas
        rows = []
        for spans in lines:
            fonts = [canvas.font(size, "Bold") for _, size, _ in spans]
            widths = [
                font.size(span[0])[0] / canvas.scale
                for font, span in zip(fonts, spans, strict=True)
            ]
            rows.append((spans, fonts, widths, max(size for _, size, _ in spans) + 5))
        wide = max(sum(widths) + 6 * (len(widths) - 1) for _, _, widths, _ in rows)
        box = pygame.Rect(0, 0, round(wide) + 24, sum(row[3] for row in rows) + 6)
        box.midtop = (round(centre[0]), round(centre[1]))
        canvas.panel(box, 13, (26, 32, 44), (12, 15, 24), border or (84, 98, 120), 236)
        y = box.y + 3
        for spans, fonts, widths, height in rows:
            x = box.centerx - (sum(widths) + 6 * (len(widths) - 1)) / 2
            tallest = max(fonts, key=lambda font: font.get_ascent())
            base = y + height / 2 + (tallest.get_ascent() - tallest.get_height() / 2) / canvas.scale
            for (words, _, colour), font, width in zip(spans, fonts, widths, strict=True):
                top = base - font.get_ascent() / canvas.scale
                canvas.blit(font.render(words, True, colour), (x, top))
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
        finished = round_.over and not busy  # Results wait for the dealer's last card.
        hands = round_.hands
        crowded = bool(round_.others)
        for index, hand in enumerate(hands):
            if not all(animator.at_rest(card) for card in hand.cards):
                continue  # Don't give away a card that is still in the air.
            border = None
            if finished:
                won = hand.result in (Result.BLACKJACK, Result.WIN, Result.DEALER_BUST)
                border = ui.GOOD if won else ui.MUTED if hand.result is Result.PUSH else ui.BAD
            elif len(hands) > 1 and index == round_.active:
                border = ui.GOLD
            if len(hands) == 1:
                lines = [total_spans(hand, 20, 11) if COMPACT else total_spans(hand, 26, 13)]
            elif crowded:  # Narrow: keep it short.
                lines = [total_spans(hand, 18, 10), [(money(hand.bet), 11, ui.MUTED)]]
            else:
                lines = [total_spans(hand, 22) + [(money(hand.bet), 12, ui.MUTED)]]
                if finished:
                    lines.append([(explain(hand, round_.dealer), 11, border)])
            below = PLAYER_Y + CARD_SIZE[1] * card_scale(len(hands), crowded) + 5
            self.badge((hand_centre(index, len(hands), crowded), below), lines, border)

    def announce(self, news):
        canvas = self.canvas
        if news.y is None and COMPACT:  # Between the hands there is room for one line.
            return self.announce_line(news)
        y = RESULT_Y if news.y is None else news.y
        headline = canvas.width_of(news.headline, 30, "Bold")
        detail = canvas.width_of(news.detail, 15) if news.detail else 0
        width = round(max(300, headline + 64, detail + 56))
        box = pygame.Rect(0, 0, width, 70 if news.detail else 52)
        box.center = (MIDDLE, y)
        canvas.shadow(box.move(0, 6), 18, 140, 14)
        canvas.panel(box, 18, (30, 37, 52), (11, 14, 22), (110, 126, 150), 236)
        top = box.y + 25 if news.detail else box.centery + 1
        canvas.text(news.headline, 30, news.colour, "Bold", center=(MIDDLE, top))
        if news.detail:
            canvas.text(news.detail, 15, (206, 214, 228), center=(MIDDLE, box.bottom - 18))

    def announce_line(self, news):
        """The headline and what goes with it side by side, in the narrow space between hands."""
        canvas = self.canvas
        headline = canvas.width_of(news.headline, 22, "Bold")
        detail = canvas.width_of(news.detail, 13) if news.detail else 0
        gap = 16 if detail else 0
        box = pygame.Rect(0, 0, round(headline + detail + gap + 44), 40)
        box.center = (MIDDLE, RESULT_Y)
        canvas.shadow(box.move(0, 5), 16, 140, 12)
        canvas.panel(box, 16, (30, 37, 52), (11, 14, 22), (110, 126, 150), 236)
        left = box.x + 22
        canvas.text(news.headline, 22, news.colour, "Bold", midleft=(left, box.centery + 1))
        if news.detail:
            canvas.text(
                news.detail, 13, (206, 214, 228), midleft=(left + headline + gap, box.centery + 1)
            )

    # The controls

    def count_pill(self, table, count):
        """The Hi-Lo count: shown, or left for the player to keep and check."""
        canvas = self.canvas
        running, true, left = count
        practice = table.count == "practice"
        pill = pygame.Rect(232, 12, 474 if practice else 306, 40)
        canvas.panel(pill, 20, (10, 13, 20), (18, 23, 33), (62, 74, 94))
        if practice:
            canvas.text("YOUR", 9, ui.MUTED, "Bold", midleft=(248, 25))
            canvas.text("COUNT", 9, ui.MUTED, "Bold", midleft=(248, 38))
            canvas.text(counting.signed(table.count_guess), 20, ui.WHITE, "Bold", center=(379, 32))
            if table.last_check:
                guess, actual = table.last_check
                if guess == actual:
                    canvas.text("Right!", 16, ui.GOOD, "Bold", midleft=(532, 25))
                else:
                    words = f"Was {counting.signed(actual)}"
                    canvas.text(words, 16, ui.BAD, "Bold", midleft=(532, 25))
            if table.count_checks:
                score = f"{table.count_right} of {table.count_checks} right"
                canvas.text(score, 10, ui.MUTED, midleft=(532, 42))
            return
        for x, label, value in (
            (250, "RUNNING", counting.signed(running)),
            (350, "TRUE", f"{true:+.1f}" if true else "0.0"),
            (440, "DECKS LEFT", f"{left / 52:.1f}"),
        ):
            canvas.text(label, 9, ui.MUTED, "Bold", topleft=(x, 16))
            canvas.text(value, 18, ui.WHITE, "Bold", topleft=(x, 27))

    def top_bar(self, theme, note, dev, table=None, count=None, perf=None):
        canvas = self.canvas
        accent = THEMES[theme].accent
        pulse = 1.0 if self.calm else 0.75 + 0.25 * math.sin(self.time * 1.6)
        halo = tuple(c // 8 * 8 for c in ui.mix(ui.BLACK, accent, 0.34 * pulse))
        lights.add(canvas, (124, 32), 260, 80, halo)
        logo = canvas.text("BLACKJACK", 24, ui.WHITE, "Bold", shadow=True, midleft=(52, 31))
        canvas.suit("S", (32, 30), 22, ui.mix(accent, ui.WHITE, 0.25))
        if dev:
            status = "DEV: nothing is saved"
            if perf:
                status += f"  ·  {perf}"
            canvas.text(status, 9, ui.BAD, topleft=(logo.x, 47))
        elif table is not None and table.save_problem:
            canvas.text("Can't save your progress here", 10, ui.AMBER, topleft=(logo.x, 47))
        if table is not None and table.tables and table.stakes != STAKES[0].name:
            limits = STAKES_BY_NAME[table.stakes]
            words = f"{limits.name.upper()} TABLE  {money(limits.min_bet)}-{money(limits.max_bet)}"
            canvas.text(words, 10, ui.GOLD, "Bold", topleft=(logo.x, 60))
        if note:
            canvas.text(note, 13, ui.AMBER, midleft=(24, 84))
        if count is not None:
            self.count_pill(table, count)
        track = pygame.Rect(761, 11, 194, 40)
        canvas.panel(track, 20, (10, 13, 20), (18, 23, 33), (62, 74, 94))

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
            if table.daily:
                run = table.daily
                left = (f"DAILY  ·  HAND {run.hand_number} OF {daily.HANDS}", left[1])
        for x, (label, value) in ((16, left), (828, right)):
            box = pygame.Rect(x, BAR_Y - 4, 180, 62)
            self.canvas.panel(box, 14, (30, 37, 50), (19, 24, 34), (58, 70, 90))
            self.canvas.text(label, 10, ui.MUTED, midtop=(box.centerx, box.y + 7))
            self.canvas.text(value, 22, ui.WHITE, "Bold", midtop=(box.centerx, box.y + 22))

    def glow(self, rect):
        canvas = self.canvas
        pulse = 1.0 if self.calm else 0.5 + 0.5 * math.sin(self.time * 4)
        for spread, alpha in ((8, 40), (4, 90), (0, 255)):
            area = rect.inflate(spread, spread)
            ring = pygame.Surface(canvas.box(area).size, pygame.SRCALPHA)
            strength = round(alpha * (0.65 + 0.35 * pulse))
            colour = (*ui.GOLD, strength)
            radius = canvas.px(16 + spread // 2)
            pygame.draw.rect(ring, colour, ring.get_rect(), canvas.px(3), radius)
            canvas.blit(ring, area.topleft)

    def button(self, button, level, held=False):
        """level is how hovered the button is, 0 to 1."""
        level = round(level * 6) / 6  # A few steps, so the shapes can be cached.
        if button.kind == "chip":
            self.chip_button(button, level)
        elif button.kind == "segment":
            self.segment(button, level)
        elif button.kind == "gear":
            self.gear(button, level)
        elif button.kind == "icon":
            self.icon(button, level)
        else:
            self.push_button(button, level, held)

    def push_button(self, button, level, held):
        canvas, rect = self.canvas, button.rect
        if not button.enabled:
            canvas.panel(rect.move(0, 3), 13, (38, 45, 58), (33, 39, 51), (52, 62, 80))
            canvas.text(button.label, 17, (98, 108, 126), center=(rect.centerx, rect.centery + 3))
            return
        base = ui.mix(button.colour, ui.WHITE, level * 0.16)
        rise = 2 if held else -round(level * 4)
        canvas.shadow(rect.move(0, 8), 13, 90 + round(level * 70), 10)
        side = ui.mix(button.colour, ui.BLACK, 0.45)
        canvas.panel(rect.move(0, 6), 13, side, side)
        face = rect.move(0, rise)
        if level:  # A halo in the button's own colour.
            light = ui.mix(button.colour, ui.WHITE, 0.45)
            for spread, alpha in ((14, 36), (8, 70), (3, 150)):
                halo = face.inflate(spread, spread)
                canvas.panel(halo, 13 + spread // 2, light, light, alpha=round(alpha * level))
        top, bottom = ui.mix(base, ui.WHITE, 0.2), ui.mix(base, ui.BLACK, 0.12)
        canvas.panel(face, 13, top, bottom, ui.mix(base, ui.WHITE, 0.34))
        canvas.text(button.label, 17, ui.WHITE, shadow=True, center=face.center)
        if button.key and len(button.key) == 1:
            cap = pygame.Rect(face.right - 21, face.y + 5, 16, 16)
            canvas.panel(cap, 4, side, side, alpha=170)
            canvas.text(button.key, 10, ui.WHITE, center=cap.center)

    def chip_button(self, button, level):
        canvas, rect = self.canvas, button.rect
        colour = button.colour if button.enabled else (52, 60, 74)
        level = level if button.enabled else 0.0
        centre = (rect.centerx, rect.centery - round(level * 7))
        size = (canvas.px(rect.w - 8), canvas.px(rect.h - 8))
        alpha, soft = 120 - round(level * 40), max(2, canvas.px(7))
        cast = ui.shadow(size, canvas.px(30), alpha, canvas.px(8), soft)
        canvas.place(cast, center=(rect.centerx, rect.centery + 5 + level * 3))
        if level:
            halo = pygame.Surface((canvas.px(82),) * 2, pygame.SRCALPHA)
            middle = (halo.get_width() / 2,) * 2
            ring = (*ui.GOLD, round(230 * level))
            pygame.draw.circle(halo, ring, middle, canvas.px(37), canvas.px(3))
            canvas.place(halo, center=centre)
        canvas.place(ui.chip(canvas.px(32), colour), center=centre)
        ink = ui.WHITE if button.enabled else (118, 128, 146)
        canvas.text(button.label, 13, ink, "Bold", shadow=True, center=centre)

    def segment(self, button, level):
        canvas, rect = self.canvas, button.rect
        if button.selected:
            blue = button.colour if not level else ui.mix(button.colour, ui.WHITE, 0.1)
            canvas.panel(rect, 17, ui.mix(blue, ui.WHITE, 0.14), blue)
        elif level:
            canvas.panel(rect, 17, (52, 62, 84), (42, 50, 70))
        ink = ui.WHITE if button.selected else ui.mix(ui.MUTED, ui.WHITE, level)
        if not button.enabled and not button.selected:
            ink = (86, 96, 114)
        canvas.text(button.label, 14, ink, center=rect.center)

    def icon(self, button, level):
        canvas, rect = self.canvas, button.rect
        tone = ui.mix((24, 30, 43), (58, 70, 96), level)
        canvas.panel(rect, 12, tone, tone, (62, 74, 94))
        canvas.text(button.label, 20, ui.WHITE, "Bold", center=rect.center)

    def gear(self, button, level):
        canvas, rect = self.canvas, button.rect
        tone = ui.mix((24, 30, 43), (58, 70, 96), level)
        canvas.panel(rect, 12, tone, tone, (62, 74, 94))
        x, y = rect.center
        for n in range(8):
            angle = n * math.tau / 8 + level * 0.6  # It turns a little under the mouse.
            end = (x + math.cos(angle) * 11, y + math.sin(angle) * 11)
            canvas.line(ui.WHITE, (x, y), end, 4)
        canvas.circle(ui.WHITE, (x, y), 8)
        canvas.circle(tone, (x, y), 3)
