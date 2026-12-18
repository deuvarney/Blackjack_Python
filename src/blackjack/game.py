"""Input and the main loop."""

import asyncio
import random
import sys

import pygame

from . import assets, view
from .cards import Deck
from .round import Round

FRAME_RATE = 60


class Game:
    def __init__(self, rng=None):
        pygame.init()
        screen = pygame.display.set_mode(view.SIZE)
        pygame.display.set_caption("Blackjack")
        self.rng = rng or random.Random()
        self.view = view.View(screen)
        self.hover_sound = assets.sound("sounds/hover.ogg", 0.5)
        self.hovered = None
        self.running = True
        self.deal()

    def deal(self):
        self.round = Round(Deck(self.rng))

    def button_at(self, pos):
        for name, corner in view.BUTTONS.items():
            if pygame.Rect(corner, view.BUTTON_SIZE).collidepoint(pos):
                if name == "deal" or self.round.in_play:
                    return name
        return None

    def press(self, name):
        if name == "deal":
            self.deal()
        elif name == "hit":
            self.round.hit()
        elif name == "stand":
            self.round.stand()

    def handle(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.press(self.button_at(event.pos))

    def update(self):
        for event in pygame.event.get():
            self.handle(event)
        hovered = self.button_at(pygame.mouse.get_pos())
        if hovered and hovered != self.hovered:
            self.hover_sound.play()
        self.hovered = hovered
        self.view.draw(self.round, hovered)
        pygame.display.update()

    async def run(self):
        clock = pygame.time.Clock()
        while self.running:
            self.update()
            # The browser paces frames itself, through the sleep.
            if sys.platform != "emscripten":
                clock.tick(FRAME_RATE)
            await asyncio.sleep(0)
        pygame.quit()
