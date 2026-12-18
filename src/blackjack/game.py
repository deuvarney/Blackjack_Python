"""Input and the main loop."""

import asyncio
import random
import sys

import pygame

from . import assets, storage, view
from .cards import Shoe
from .round import Action
from .rules import RULES
from .table import Table

FRAME_RATE = 60

KEYS = {
    pygame.K_h: "hit",
    pygame.K_s: "stand",
    pygame.K_d: "double",
    pygame.K_p: "split",
    pygame.K_r: "surrender",
    pygame.K_y: "insure",
    pygame.K_i: "insure",
    pygame.K_n: "decline",
    pygame.K_1: "chip5",
    pygame.K_2: "chip25",
    pygame.K_3: "chip100",
    pygame.K_BACKSPACE: "clear",
    pygame.K_RETURN: "deal",
    pygame.K_KP_ENTER: "deal",
    pygame.K_SPACE: "deal",
}


class Game:
    def __init__(self, store=None, rng=None, stacked=()):
        pygame.init()
        screen = pygame.display.set_mode(view.SIZE)
        pygame.display.set_caption("Blackjack")
        shoe = Shoe(rng or random.Random(), RULES.decks, RULES.penetration, stacked)
        self.table = Table(shoe, store or storage.default_store())
        self.view = view.View(screen)
        self.sounds = {
            name: assets.sound(name, volume)
            for name, volume in (
                ("hover", 0.3),
                ("deal", 0.6),
                ("chip", 0.6),
                ("shuffle", 0.6),
                ("win", 0.6),
            )
        }
        self.hovered = None
        self.running = True

    def button_at(self, pos):
        for button in view.buttons(self.table):
            if button.enabled and button.rect.collidepoint(pos):
                return button.name
        return None

    def press(self, name):
        """Press a button by name. Does nothing unless it is on screen and enabled."""
        table = self.table
        if name == "deal" and table.broke:
            name = "restart"
        if name not in {button.name for button in view.buttons(table) if button.enabled}:
            return
        sound = None
        if name.startswith("chip"):
            table.add_chip(int(name.removeprefix("chip")) * 100)
            sound = "chip"
        elif name == "clear":
            table.clear_bet()
        elif name == "restart":
            table.start_over()
        elif name == "deal":
            table.deal()
            sound = "shuffle" if table.shuffled else "deal"
        else:
            table.act(Action(name))
            sound = "deal" if name in ("hit", "double", "split") else None
        if table.round and table.round.over and table.round.net > 0:
            if name not in ("clear", "restart") and not name.startswith("chip"):
                sound = "win"
        if sound:
            self.sounds[sound].play()

    def handle(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.press(self.button_at(event.pos))
        elif event.type == pygame.KEYDOWN and event.key in KEYS:
            self.press(KEYS[event.key])

    def update(self):
        for event in pygame.event.get():
            self.handle(event)
        hovered = self.button_at(pygame.mouse.get_pos())
        if hovered and hovered != self.hovered:
            self.sounds["hover"].play()
        self.hovered = hovered
        self.view.draw(self.table, hovered)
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
