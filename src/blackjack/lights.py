"""Moving light: bulbs round the rail, lamps over the felt, drifting motes and confetti."""

import functools
import math
import random

import pygame

from . import scene, ui
from .themes import THEMES

PATTERNS = ("chase", "wave", "twinkle", "alternate")
BULB_GAP = 34
STEPS = 6  # Brightness levels, so each glow is only drawn once.


@functools.lru_cache(maxsize=600)
def glow(width, height, colour):
    """Light on black, to be added to what is underneath."""
    small = pygame.Surface((24, 24))
    for step in range(12):
        share = (step + 1) / 12
        pygame.draw.circle(small, ui.mix(ui.BLACK, colour, share**2), (12, 12), 12 - step)
    return pygame.transform.smoothscale(small, (width, height))


def add(canvas, centre, width, height, colour):
    """Shine a soft light of this size on the canvas."""
    image = glow(canvas.px(width), canvas.px(height), colour)
    canvas.place(image, pygame.BLEND_RGB_ADD, center=centre)


class Lights:
    def __init__(self, seed=11):
        self.rng = random.Random(seed)  # Its own, so light never changes the deal.
        self.time = 0.0
        self.bulbs = scene.rail_points(BULB_GAP)
        self.phases = [self.rng.random() for _ in self.bulbs]
        self.pattern, self.change_at = "chase", 7.0
        self.motes = [self._mote(self.rng.uniform(0, scene.RAIL.bottom)) for _ in range(34)]
        self.confetti = []
        self.flash, self.flash_until = None, 0.0

    def relayout(self):
        """The table moved: put the bulbs on its new rail."""
        self.bulbs = scene.rail_points(BULB_GAP)
        self.phases = [self.rng.random() for _ in self.bulbs]
        self.motes = [self._mote(self.rng.uniform(0, scene.RAIL.bottom)) for _ in range(34)]

    def _mote(self, y):
        rng = self.rng
        return [rng.uniform(0, 1024), y, rng.uniform(6, 20), rng.uniform(0, math.tau), rng.random()]

    def update(self, dt):
        self.time += dt
        if self.time >= self.change_at:
            self.pattern = self.rng.choice([p for p in PATTERNS if p != self.pattern])
            self.change_at = self.time + self.rng.uniform(5, 10)
        for mote in self.motes:
            mote[1] -= mote[2] * dt
            if mote[1] < -10:
                mote[:] = self._mote(scene.RAIL.bottom)
        for piece in self.confetti:
            piece[0] += piece[2] * dt
            piece[1] += piece[3] * dt
            piece[2] *= 1 - 0.9 * dt
            piece[3] += 420 * dt
            piece[5] -= dt
            piece[6] += piece[7] * dt
        self.confetti = [p for p in self.confetti if p[5] > 0]

    def cheer(self, theme, origin, colour, pieces):
        """Flash the bulbs in colour and, for a win, throw confetti."""
        self.flash, self.flash_until = colour, self.time + 1.6
        rng = self.rng
        colours = THEMES[theme].lights + (ui.WHITE, ui.GOLD)
        for _ in range(pieces):
            angle = rng.uniform(-math.pi, 0)  # Upwards.
            speed = rng.uniform(140, 520)
            self.confetti.append(
                [
                    origin[0] + rng.uniform(-60, 60),
                    origin[1],
                    math.cos(angle) * speed,
                    math.sin(angle) * speed,
                    rng.choice(colours),
                    rng.uniform(1.2, 2.4),
                    rng.uniform(0, math.tau),
                    rng.uniform(-9, 9),
                ]
            )

    def level(self, number):
        """How bright a bulb is now, 0 to 1."""
        t = self.time
        if t < self.flash_until:
            return 1.0 if (number + int(t * 9)) % 2 else 0.35
        if self.pattern == "chase":
            return max(0.12, 1 - ((t * 9 - number) % 6) / 3)
        if self.pattern == "wave":
            return 0.5 + 0.45 * math.sin(number * 0.42 - t * 3.2)
        if self.pattern == "twinkle":
            return max(0.12, math.sin(t * 2.4 + self.phases[number] * 40) ** 5)
        return 0.9 if (number + int(t * 2.2)) % 2 else 0.18

    def felt(self, canvas, theme):
        """Lamps wandering over the cloth. Draw these under the cards."""
        t = self.time
        canvas.clip(scene.RAIL.inflate(-66, -66))
        for n, colour in enumerate(THEMES[theme].beams):
            x = 512 + math.sin(t * (0.23 + 0.07 * n) + n * 2.6) * 390
            y = (
                scene.RAIL.centery
                - 5
                + math.cos(t * (0.31 + 0.05 * n) + n * 1.7) * scene.RAIL.h * 0.3
            )
            add(canvas, (x, y), 420, 270, ui.mix(ui.BLACK, colour, 0.3))
        canvas.clip()

    def rail(self, canvas, theme, moving=True):
        """The bulbs set into the rail."""
        colours = THEMES[theme].lights
        flashing = self.time < self.flash_until
        for number, spot in enumerate(self.bulbs):
            colour = self.flash if flashing else colours[(number // 3) % len(colours)]
            level = self.level(number) if moving else 0.45
            level = round(level * STEPS) / STEPS
            if level:
                halo = ui.mix(ui.BLACK, colour, 0.75 * level)
                add(canvas, spot, 38, 38, halo)
            canvas.circle(ui.mix((40, 32, 30), colour, level), spot, 4)
            if level > 0.6:
                canvas.circle(ui.mix(colour, ui.WHITE, 0.8), spot, 2)

    def air(self, canvas, theme):
        """Dust catching the light, over everything on the table."""
        colours = THEMES[theme].lights
        for x, y, _, phase, depth in self.motes:
            shine = 0.5 + 0.5 * math.sin(self.time * 1.3 + phase * 3)
            colour = ui.mix(ui.BLACK, colours[int(depth * len(colours))], 0.12 + 0.3 * shine)
            size = 6 + 2 * int(depth * 4)
            colour = tuple(c // 16 * 16 for c in colour)
            spot = (x + math.sin(self.time * 0.5 + phase) * 14, y)
            add(canvas, spot, size, size, colour)

    def shower(self, canvas):
        for x, y, _, _, colour, life, turn, _ in self.confetti:
            long, wide = 7, 7 * abs(math.cos(turn * 1.7)) * 0.6 + 1
            across = (math.cos(turn) * long, math.sin(turn) * long)
            down = (-math.sin(turn) * wide, math.cos(turn) * wide)
            corners = [
                (x + a * across[0] + d * down[0], y + a * across[1] + d * down[1])
                for a, d in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5))
            ]
            shade = colour if life > 0.4 else ui.mix((40, 40, 50), colour, life / 0.4)
            canvas.polygon(shade, corners)
