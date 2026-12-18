"""Layout and drawing of the table."""

from typing import NamedTuple

import pygame

from . import cardart
from .hand import Hand
from .round import Phase, explain
from .rules import FELT, money

SIZE = (600, 525)
CARD_SIZE = cardart.SIZE
DEALER_Y, PLAYER_Y = 48, 285
SHOE_POS = (512, 175)
MIDDLE = 270  # Centre of the messages, left of the shoe.

BACKGROUND = (0, 200, 0)
FELT_TEXT = (0, 60, 0)
WHITE, BLACK, BLUE = (255, 255, 255), (0, 0, 0), (0, 0, 250)
CYAN, RED, GOLD = (0, 255, 255), (250, 0, 0), (255, 215, 0)
HOVER, DISABLED = (150, 150, 150), (100, 100, 100)


class Button(NamedTuple):
    name: str
    rect: pygame.Rect
    label: str
    colour: tuple
    enabled: bool = True


def _slot(n):
    """One of five places in the bottom row."""
    return pygame.Rect(26 + 112 * n, 445, 100, 50)


CHIP_COLOURS = ((200, 0, 0), (0, 110, 40), (20, 20, 20))
ACTION_BUTTONS = (
    ("hit", "Hit", (200, 0, 0)),
    ("stand", "Stand", (200, 200, 0)),
    ("double", "Double", (0, 130, 160)),
    ("split", "Split", (130, 60, 170)),
    ("surrender", "Surrender", (120, 75, 40)),
)


def buttons(table):
    """The buttons on screen. Only the enabled ones can be pressed."""
    label = "Coach: on" if table.coach else "Coach: off"
    coach = Button("coach", pygame.Rect(492, 8, 98, 26), label, (0, 100, 130))
    return _play_buttons(table) + [coach]


def _play_buttons(table):
    if table.broke:
        return [Button("restart", _slot(2), "Start over", (0, 0, 200))]
    if table.betting:
        limit = min(table.balance, table.rules.max_bet)
        chips = [
            Button(
                f"chip{chip // 100}",
                _slot(n),
                money(chip),
                CHIP_COLOURS[n],
                table.bet + chip <= limit,
            )
            for n, chip in enumerate(table.rules.chips)
        ]
        return chips + [
            Button("clear", _slot(3), "Clear", (90, 90, 160), table.bet > 0),
            Button("deal", _slot(4), "Deal", (0, 0, 200), table.can_deal()),
        ]
    round_ = table.round
    if round_.phase is Phase.INSURANCE:
        cost = money(round_.hands[0].bet // 2)
        return [
            Button("insure", _slot(1), f"Insure {cost}", (0, 130, 160)),
            Button("decline", _slot(3), "No thanks", (0, 0, 200)),
        ]
    allowed = {action.value for action in round_.actions()}
    return [
        Button(name, _slot(n), label, colour, name in allowed)
        for n, (name, label, colour) in enumerate(ACTION_BUTTONS)
    ]


def card_positions(count, y, hands=1, index=0):
    """Where the cards of a hand go. Long and split hands overlap to stay on screen."""
    if hands == 1:
        if count <= 5:
            x, step = 100, 100
        else:
            x, step = 10, (SIZE[0] - 20 - CARD_SIZE[0]) / (count - 1)
    else:
        slot = (SIZE[0] - 20) / hands
        step = min(40, (slot - 8 - CARD_SIZE[0]) / (count - 1)) if count > 1 else 0
        x = 10 + slot * index + (slot - CARD_SIZE[0] - step * (count - 1)) / 2
    return [(x + step * n, y) for n in range(count)]


def layout(round_):
    """Every card on the table as (card, position, face up)."""
    dealer = round_.dealer.cards
    placed = [
        (card, pos, n == 0 or round_.over)
        for n, (card, pos) in enumerate(
            zip(dealer, card_positions(len(dealer), DEALER_Y), strict=True)
        )
    ]
    for index, hand in enumerate(round_.hands):
        spots = card_positions(len(hand.cards), PLAYER_Y, len(round_.hands), index)
        placed += [(card, pos, True) for card, pos in zip(hand.cards, spots, strict=True)]
    return placed


def messages(table):
    """The lines in the middle of the table, as (text, colour)."""
    round_ = table.round
    if table.broke:
        return [("Out of chips", RED), ("Start over with a new bankroll", WHITE)]
    if round_ is None:
        return [("Place your bet, then deal", WHITE)]
    if round_.phase is Phase.INSURANCE:
        return [("Dealer shows an ace. Insurance?", WHITE)]
    if not round_.over:
        return [("Shoe shuffled", WHITE)] if table.shuffled else []
    lines = []
    for n, hand in enumerate(round_.hands, 1):
        prefix = f"Hand {n}: " if len(round_.hands) > 1 else ""
        lines.append((prefix + explain(hand, round_.dealer), WHITE))
    if round_.insurance:
        won = round_.dealer.natural
        lines.append(("Insurance pays 2:1" if won else "Insurance lost", WHITE))
    if round_.net > 0:
        lines.append((f"You win {money(round_.net)}", CYAN))
    elif round_.net < 0:
        lines.append((f"You lose {money(-round_.net)}", RED))
    else:
        lines.append(("Your money back", WHITE))
    return lines


class View:
    def __init__(self, screen):
        self.screen = screen
        self.large = pygame.font.Font(None, 26)
        self.medium = pygame.font.Font(None, 22)
        self.small = pygame.font.Font(None, 19)

    def text(self, font, words, colour, **place):
        image = font.render(words, True, colour)
        self.screen.blit(image, image.get_rect(**place))

    def draw(self, table, animator, hovered=None, advice=None, note="", dev=False):
        """advice is the button the coach suggests, note its last correction."""
        self.screen.fill(BACKGROUND)
        self.shoe(table.shoe)
        self.text(self.small, FELT, FELT_TEXT, midtop=(MIDDLE + 5, 161))
        busy = animator.busy
        if table.round:
            self.cards(table.round, animator)
            self.totals(table.round, busy)
        if not busy:
            for n, (words, colour) in enumerate(messages(table)):
                self.text(self.large, words, colour, midtop=(MIDDLE, 185 + 19 * n))
        self.money(table, busy)
        # While the dealer plays out, show the finished hand's buttons, all greyed.
        waiting = busy and table.round is not None and table.round.over
        if waiting:
            for n, (_, label, colour) in enumerate(ACTION_BUTTONS):
                self.button(Button("", _slot(n), label, colour, False), False)
        for button in buttons(table):
            if waiting and button.name != "coach":
                continue
            self.button(button, button.name == hovered)
            if button.name == advice and not busy:
                pygame.draw.rect(self.screen, GOLD, button.rect.inflate(8, 8), 4)
        if note:
            self.text(self.small, note, BLACK, topleft=(12, 6))
        if dev:
            self.text(self.small, "DEV: nothing is saved", RED, topright=(484, 6))
        self.hints(table)

    def shoe(self, shoe):
        self.screen.blit(cardart.back(), SHOE_POS)
        gauge = pygame.Rect(SHOE_POS[0], SHOE_POS[1] + CARD_SIZE[1] + 3, CARD_SIZE[0], 6)
        pygame.draw.rect(self.screen, FELT_TEXT, gauge)
        left = gauge.width * len(shoe.cards) / shoe.size
        pygame.draw.rect(self.screen, WHITE, (gauge.x, gauge.y, left, gauge.height))
        # The cut card: the shoe is shuffled once the white bar reaches it.
        cut = gauge.x + gauge.width * shoe.cut / shoe.size
        pygame.draw.rect(self.screen, GOLD, (cut - 1, gauge.y - 2, 3, gauge.height + 4))

    def cards(self, round_, animator):
        # In deal order, so a card in flight passes over those already down.
        for card in round_.dealt:
            look = animator.look(card)
            if look is None:
                continue
            (x, y), face_up, width = look
            image = cardart.face(card) if face_up else cardart.back()
            if width < 1:
                image = pygame.transform.smoothscale(
                    image, (max(1, round(CARD_SIZE[0] * width)), CARD_SIZE[1])
                )
            self.screen.blit(image, (x + (CARD_SIZE[0] - image.get_width()) / 2, y))

    def totals(self, round_, busy):
        dealer = round_.dealer_showing
        if round_.over and not busy:
            words = dealer.total
        else:
            up = Hand(round_.dealer.cards[:1]).value
            words = f"shows {'A' if up == 11 else up}"
        self.text(self.medium, f"Dealer: {words}", BLUE, topleft=(125, 24))
        if busy:
            return  # Don't give away a card that is still in the air.
        hands = round_.hands
        if len(hands) == 1:
            self.text(self.medium, f"Player: {hands[0].total}", BLUE, topleft=(125, 394))
            return
        slot = (SIZE[0] - 20) / len(hands)
        for index, hand in enumerate(hands):
            centre = 10 + slot * (index + 0.5)
            if not round_.over and index == round_.active:
                pygame.draw.rect(self.screen, GOLD, (centre - 40, 386, 80, 4))
            words = f"{hand.total} · {money(hand.bet)}"
            self.text(self.small, words, BLUE, midtop=(centre, 395))

    def money(self, table, busy):
        bet = table.bet if table.betting else table.round.staked
        balance = table.balance
        if busy and table.round.over:
            balance -= table.round.returned  # Not paid until the cards are down.
        self.text(self.large, f"Bank {money(balance)}", BLACK, topleft=(26, 418))
        self.text(self.large, f"Bet {money(bet)}", BLACK, topright=(574, 418))

    def button(self, button, hovered):
        rect, colour = button.rect, button.colour
        if not button.enabled:
            colour = DISABLED
        elif hovered:
            rect, colour = rect.move(5, 5), HOVER
        if button.name.startswith("chip"):
            centre = rect.center
            pygame.draw.circle(self.screen, colour, centre, 25)
            pygame.draw.circle(self.screen, WHITE, centre, 25, 3)
            pygame.draw.circle(self.screen, WHITE, centre, 18, 1)
        else:
            pygame.draw.rect(self.screen, colour, rect)
        self.text(self.medium, button.label, WHITE, center=rect.center)

    def hints(self, table):
        if table.broke:
            words = "Enter: start over"
        elif table.betting:
            words = "1 2 3: add chips  ·  Backspace: clear  ·  Enter: deal"
        elif table.round.phase is Phase.INSURANCE:
            words = "Y: insure  ·  N: no thanks"
        else:
            words = "H: hit  ·  S: stand  ·  D: double  ·  P: split  ·  R: surrender  ·  C: coach"
        self.text(self.small, words, FELT_TEXT, midtop=(SIZE[0] / 2, 506))
