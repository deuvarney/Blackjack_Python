"""Drawing the table."""

import pygame

from . import cardart
from .round import Outcome

SIZE = (600, 525)
BACKGROUND = (0, 200, 0)
CARD_SIZE = cardart.SIZE
BUTTON_SIZE = (75, 50)
BUTTONS = {"deal": (100, 445), "hit": (250, 445), "stand": (400, 445)}
BUTTON_COLOURS = {"deal": (0, 0, 200), "hit": (200, 0, 0), "stand": (200, 200, 0)}
HOVER = (150, 150, 150)
DISABLED = (100, 100, 100)
OUTCOME_COLOURS = {
    Outcome.BUST: (250, 0, 0),
    Outcome.WIN: (0, 255, 255),
    Outcome.LOSS: (250, 0, 0),
    Outcome.PUSH: (255, 255, 255),
}


def card_positions(count, y):
    """Where the cards of a hand go. Long hands overlap to stay on screen."""
    if count <= 5:
        x, step = 100, 100
    else:
        x, step = 10, (SIZE[0] - 20 - CARD_SIZE[0]) / (count - 1)
    return [(x + step * n, y) for n in range(count)]


class View:
    def __init__(self, screen):
        self.screen = screen
        self.large = pygame.font.SysFont("arial", 20)
        self.small = pygame.font.SysFont("arial", 15)

    def text(self, font, words, colour, pos):
        self.screen.blit(font.render(words, True, colour), pos)

    def hand(self, hand, y, hide_from=None):
        for n, (card, pos) in enumerate(
            zip(hand.cards, card_positions(len(hand.cards), y), strict=True)
        ):
            hidden = hide_from is not None and n >= hide_from
            self.screen.blit(cardart.back() if hidden else cardart.face(card), pos)

    def draw(self, round_, hovered):
        self.screen.fill(BACKGROUND)
        self.screen.blit(cardart.back(), (400, 185))
        for name, (x, y) in BUTTONS.items():
            colour = BUTTON_COLOURS[name]
            if name != "deal" and not round_.in_play:
                colour = DISABLED
            elif name == hovered:
                colour, x, y = HOVER, x + 5, y + 5
            pygame.draw.rect(self.screen, colour, ((x, y), BUTTON_SIZE))
            self.text(self.small, name.title(), (255, 255, 255), (x + 15, y + 15))
        self.hand(round_.player, 300)
        self.hand(round_.dealer, 65, hide_from=1 if round_.in_play else None)
        if round_.outcome:
            colour = OUTCOME_COLOURS[round_.outcome]
            self.text(self.large, round_.outcome.value, colour, (175, 225))
        blue = (0, 0, 250)
        self.text(self.small, f"Player Hand Count: {round_.player.value}", blue, (125, 420))
        self.text(self.small, f"Computer Hand Count: {round_.dealer_showing}", blue, (125, 25))
