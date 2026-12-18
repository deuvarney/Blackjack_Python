"""Input and the main loop."""

import asyncio
import random
import sys

import pygame

from . import assets, storage, view
from .animation import Animator
from .cards import Shoe
from .round import Action
from .rules import RULES
from .strategy import advise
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
    pygame.K_c: "coach",
}


class Game:
    def __init__(self, store=None, rng=None, stacked=(), dev=False):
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
        self.animator = Animator(view.SHOE_POS)
        self.dev = dev
        self.note = ""  # The coach's last correction.
        self.mistakes = 0
        self.celebrate = False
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
        if name == "coach":
            table.coach = not table.coach
            table.save()
            self.note = ""
        elif name.startswith("chip"):
            table.add_chip(int(name.removeprefix("chip")) * 100)
            sound = "chip"
        elif name == "clear":
            table.clear_bet()
        elif name == "restart":
            table.start_over()
        elif name == "deal":
            self.note, self.celebrate = "", False
            table.deal()
            sound = "shuffle" if table.shuffled else None
            self.celebrate = table.round.over and table.round.net > 0
        else:
            self.check(Action(name))
            table.act(Action(name))
            self.celebrate = table.round.over and table.round.net > 0
        if sound:
            self.sounds[sound].play()
        self.sync()

    def check(self, action):
        """With the coach on, note a move that differs from basic strategy."""
        self.note = ""
        if not self.table.coach:
            return
        best = advise(self.table.round)
        if action is not best:
            self.mistakes += 1
            words = {"decline": "no insurance"}.get(best.value, best.value)
            self.note = f"Basic strategy: {words}  ·  mistakes: {self.mistakes}"

    def sync(self):
        round_ = self.table.round
        self.animator.sync(round_, view.layout(round_) if round_ else [])

    def advice(self):
        round_ = self.table.round
        if self.table.coach and round_ and not round_.over:
            return advise(round_).value
        return None

    def handle(self, event):
        if event.type == pygame.QUIT:
            self.running = False
            return
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            name = None
        elif event.type == pygame.KEYDOWN and event.key in KEYS:
            name = KEYS[event.key]
        else:
            return
        if self.animator.busy:
            self.animator.skip()  # The first click or key only hurries the cards.
        else:
            self.press(name or self.button_at(event.pos))

    def update(self, dt=0.0):
        for event in pygame.event.get():
            self.handle(event)
        if self.animator.update(dt):
            self.sounds["deal"].play()
        if self.celebrate and not self.animator.busy:
            self.celebrate = False
            self.sounds["win"].play()
        hovered = self.button_at(pygame.mouse.get_pos())
        if hovered and hovered != self.hovered:
            self.sounds["hover"].play()
        self.hovered = hovered
        self.view.draw(self.table, self.animator, hovered, self.advice(), self.note, dev=self.dev)
        pygame.display.update()

    async def run(self):
        clock = pygame.time.Clock()
        # The browser paces frames itself, through the sleep.
        limit = 0 if sys.platform == "emscripten" else FRAME_RATE
        while self.running:
            self.update(clock.tick(limit) / 1000)
            await asyncio.sleep(0)
        pygame.quit()
