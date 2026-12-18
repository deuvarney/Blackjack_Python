"""Drawing the table."""

import pygame

from . import assets
from .cards import RANKS, SUITS
from .round import Outcome

SIZE = (600, 525)
BACKGROUND = (0, 200, 0)
CARD_SIZE = (73, 98)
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


class View:
    def __init__(self, screen):
        self.screen = screen
        self.cards = assets.image("cards.png")
        self.back = assets.image("card_back.png")
        self.large = pygame.font.SysFont("arial", 20)
        self.small = pygame.font.SysFont("arial", 15)

    def text(self, font, words, colour, pos):
        self.screen.blit(font.render(words, True, colour), pos)

    def hand(self, hand, y):
        x, step = {6: (25, 95), 7: (10, 85)}.get(len(hand.cards), (100, 100))
        for n, card in enumerate(hand.cards):
            area = (CARD_SIZE[0] * RANKS.index(card.rank), CARD_SIZE[1] * SUITS.index(card.suit))
            self.screen.blit(self.cards, (x + step * n, y), (area, CARD_SIZE))

    def draw(self, round_, hovered):
        self.screen.fill(BACKGROUND)
        self.screen.blit(self.back, (400, 185))
        for name, (x, y) in BUTTONS.items():
            colour = BUTTON_COLOURS[name]
            if name != "deal" and not round_.in_play:
                colour = DISABLED
            elif name == hovered:
                colour, x, y = HOVER, x + 5, y + 5
            pygame.draw.rect(self.screen, colour, ((x, y), BUTTON_SIZE))
            self.text(self.small, name.title(), (255, 255, 255), (x + 15, y + 15))
        self.hand(round_.player, 300)
        self.hand(round_.dealer, 65)
        if round_.outcome:
            colour = OUTCOME_COLOURS[round_.outcome]
            self.text(self.large, round_.outcome.value, colour, (175, 225))
        blue = (0, 0, 250)
        self.text(self.small, f"Player Hand Count: {round_.player.value}", blue, (125, 420))
        self.text(self.small, f"Computer Hand Count: {round_.dealer.value}", blue, (125, 25))
