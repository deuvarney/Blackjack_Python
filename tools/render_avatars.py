"""Render the layers of the portraits used in the game: lit, sculpted heads.

    uv run --group art python tools/render_avatars.py [--classic | --hires] [name ...]

The default makes the current portraits (src/assets/avatars); --classic makes the first ones
(src/assets/avatars/classic) that the game still draws without the portraits_v2 flag. --hires makes
the dealer's larger layers (src/assets/avatars/hires), which the desktop uses on large screens.

Each character is a height field (how far every point stands towards the viewer) built from
ellipsoids and ridges, then lit with a key light, fill, rim light, cast shadows and ambient
occlusion. A sheet holds three layers side by side: what stays still (shoulders, neck and
background), the head, and the nose. The game moves them against each other and draws the
eyes, brows and mouth itself, so expressions change smoothly.
"""

import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import NamedTuple

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from blackjack.avatars import CLASSIC_FACES, DOWN, FACES, SOURCE_SIZE, ZOOM  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "src" / "assets" / "avatars"
SMOOTH = 3  # Rendered this much larger, then averaged down.
EMPTY = -10.0


class Person(NamedTuple):
    style: str  # Of hair.
    shirt: tuple
    backdrop: tuple
    width: float = 1.0  # Of the jaw.
    stubble: float = 0.0
    freckles: float = 0.0
    # What makes a face older, all from 0 to 1 and none of them in the classic portraits.
    age: float = 0.0  # Lines, bags under the eyes.
    grey: float = 0.0  # Silver in the hair, beard and brows.
    heavy: float = 0.0  # A stronger brow, hollower cheeks.
    moustache: float = 0.0
    beard: float = 0.0
    recede: float = 0.0  # The hairline at the temples.
    long: float = 0.0  # Hair that falls past the jaw.


# Skin, hair and face colours are in blackjack.avatars (FACES and CLASSIC_FACES), which the game
# draws from too.
PEOPLE = {
    "dealer": Person("slick", (236, 236, 232), (0, 0, 0), 1.06, 0.0, 0.0, 0.35, 0.25, 0.45, 0.9),
    "ruby": Person("bob", (30, 92, 108), (92, 74, 58), 0.95, 0.0, 0.45, 0.25, 0.0, 0.2, long=1.0),
    "max": Person(
        "short", (128, 44, 40), (52, 68, 88), 1.1, 0.0, 0.0, 0.3, 0.15, 0.6, 0.8, 0.85, 0.35
    ),
    "iris": Person("bun", (86, 60, 128), (60, 84, 72), 0.93, 0.0, 0.0, 0.3, 0.15, 0.35),
    "sam": Person("curls", (44, 96, 64), (96, 62, 70), 1.04, 0.0, 0.0, 0.25, 0.05, 0.5, 0.0),
}
CLASSIC_PEOPLE = {
    "dealer": Person("slick", (236, 236, 232), (0, 0, 0), 1.04, 0.18),
    "ruby": Person("bob", (30, 92, 108), (92, 74, 58), 0.92, 0.0, 0.5),
    "max": Person("short", (128, 44, 40), (52, 68, 88), 1.06, 0.55),
    "iris": Person("bun", (86, 60, 128), (60, 84, 72), 0.9),
    "sam": Person("curls", (44, 96, 64), (96, 62, 70), 1.0, 0.3),
}
STYLES = {
    "": (PEOPLE, FACES),
    "classic": (CLASSIC_PEOPLE, CLASSIC_FACES),
    "hires": (PEOPLE, FACES),  # Only the dealer, at a larger size, for large high density screens.
}


class Canvas:
    def __init__(self, size):
        line = (np.arange(size, dtype=np.float32) + 0.5) / size * 2 - 1
        x, y = np.meshgrid(line, line)
        self.x, self.y = x * ZOOM, y * ZOOM + DOWN  # Position in the sculpture.
        self.size = size
        self.z = np.full((size, size), EMPTY, np.float32)
        self.colour = np.zeros((size, size, 3), np.float32)
        self.shine = np.zeros((size, size), np.float32)  # Strength of highlights.
        self.gloss = np.full((size, size), 16.0, np.float32)  # Their tightness.
        self.skin = np.zeros((size, size), np.float32)

    def blend(self, weight, colour, shine, gloss, skin):
        w = weight[..., None]
        self.colour = self.colour * (1 - w) + np.asarray(colour, np.float32) * w
        self.shine += (shine - self.shine) * weight
        self.gloss += (gloss - self.gloss) * weight
        self.skin += (skin - self.skin) * weight

    def put(self, height, colour, shine=0.1, gloss=14, skin=0.0, merge=0.0):
        """Add a solid. With merge, it flows smoothly into what is already there."""
        here, there = height > EMPTY + 1, self.z > EMPTY + 1
        if merge:
            share = np.clip(0.5 + 0.5 * (height - self.z) / merge, 0, 1)
            joined = self.z * (1 - share) + height * share + merge * share * (1 - share)
            both = here & there
            self.z = np.where(both, joined, np.where(here, height, self.z))
            weight = np.where(both, share, (here & ~there).astype(np.float32))
        else:
            weight = (here & (height > self.z)).astype(np.float32)
            self.z = np.where(weight > 0, height, self.z)
        self.blend(weight.astype(np.float32), colour, shine, gloss, skin)

    def paint(self, alpha, colour, shine=None, gloss=None):
        """Colour what is already there, without changing its shape."""
        alpha = np.clip(alpha, 0, 1) * (self.z > EMPTY + 1)
        w = alpha[..., None]
        self.colour = self.colour * (1 - w) + np.asarray(colour, np.float32) * w
        if shine is not None:
            self.shine += (shine - self.shine) * alpha
        if gloss is not None:
            self.gloss += (gloss - self.gloss) * alpha

    def raise_by(self, amount):
        self.z = np.where(self.z > EMPTY + 1, self.z + amount, self.z)

    def near(self, x, y):
        """The index of the pixel at a point."""
        row, column = ((y - DOWN) / ZOOM + 1) / 2, (x / ZOOM + 1) / 2
        return (
            min(self.size - 1, max(0, int(row * self.size))),
            min(self.size - 1, max(0, int(column * self.size))),
        )

    # Shapes

    def ellipsoid(self, cx, cy, cz, rx, ry, rz):
        q = 1 - ((self.x - cx) / rx) ** 2 - ((self.y - cy) / ry) ** 2
        return np.where(q > 0, cz + rz * np.sqrt(np.maximum(q, 0)), EMPTY).astype(np.float32)

    def oval(self, cx, cy, rx, ry, soft=0.25):
        """A soft-edged mask."""
        d = np.sqrt(((self.x - cx) / rx) ** 2 + ((self.y - cy) / ry) ** 2)
        return np.clip((1 + soft - d) / (2 * soft), 0, 1)

    def along(self, points):
        """Distance to a line through points, and how far along it (0 to 1)."""
        best = np.full(self.x.shape, 9.0, np.float32)
        where = np.zeros(self.x.shape, np.float32)
        parts = len(points) - 1
        for n, ((ax, ay), (bx, by)) in enumerate(zip(points, points[1:], strict=False)):
            dx, dy = bx - ax, by - ay
            t = np.clip(
                ((self.x - ax) * dx + (self.y - ay) * dy) / (dx * dx + dy * dy + 1e-9), 0, 1
            )
            d = np.hypot(self.x - ax - dx * t, self.y - ay - dy * t)
            closer = d < best
            best = np.where(closer, d, best)
            where = np.where(closer, (n + t) / parts, where)
        return best, where

    def ridge(self, points, radius, height, taper=0.0):
        """Raise a rounded ridge along a line. Returns its mask."""
        d, t = self.along(points)
        r = radius * (1 - taper * np.abs(2 * t - 1) ** 2)
        profile = np.sqrt(np.clip(1 - (d / np.maximum(r, 1e-4)) ** 2, 0, 1))
        self.raise_by(profile * height)
        return np.clip((r - d) / (radius * 0.35) + 0.3, 0, 1)


def noise(size, cell, seed):
    """Smooth random values from -1 to 1."""
    rng = np.random.default_rng(seed)
    n = size // cell + 3
    grid = rng.uniform(-1, 1, (n, n)).astype(np.float32)
    at = np.arange(size) / cell
    low = at.astype(int)
    f = (at - low).astype(np.float32)
    f = f * f * (3 - 2 * f)
    rows = grid[low] * (1 - f)[:, None] + grid[low + 1] * f[:, None]
    return rows[:, low] * (1 - f) + rows[:, low + 1] * f


def blur(values, radius):
    for axis in (0, 1):
        pad = [(radius + 1, radius) if a == axis else (0, 0) for a in (0, 1)]
        total = np.cumsum(np.pad(values, pad, mode="edge"), axis=axis, dtype=np.float64)
        span = 2 * radius + 1
        values = (
            np.take(total, range(span, total.shape[axis]), axis=axis)
            - np.take(total, range(0, total.shape[axis] - span), axis=axis)
        ) / span
    return values.astype(np.float32)


def shade_of(colour, factor):
    return tuple(min(255, c * factor) for c in colour)


def body(person, look, size):
    """Shoulders, clothes and neck: the parts that stay still."""
    c = Canvas(size)
    skin = look.skin
    fine = noise(size, max(2, size // 190), 5)
    if person.style == "bob":  # Hair behind the neck.
        reach = 0.62 + 0.36 * person.long
        back = c.ellipsoid(
            0, -0.08 + 0.18 * person.long, -0.24, 0.47 + 0.05 * person.long, reach, 0.3
        )
        c.put(back, shade_of(look.hair, 0.7), 0.25, 20)

    torso = c.ellipsoid(0, 1.05, -0.3, 1.0, 0.57, 0.34)
    c.put(torso, person.shirt, 0.08, 10)
    cloth = (c.z > EMPTY + 1) & (c.y > 0.45)
    c.raise_by(fine * 0.0006 + noise(size, size // 16, 3) * 0.006)

    neck = np.hypot(c.x / (0.19 * person.width), np.maximum(0, np.abs(c.y - 0.34) - 0.3) / 0.12)
    neck_z = np.where(neck < 1, -0.1 + 0.19 * np.sqrt(np.maximum(1 - neck**2, 0)), EMPTY)
    c.put(neck_z.astype(np.float32), shade_of(skin, 0.94), 0.1, 14, 1.0)

    if person.style == "slick":  # The dealer's waistcoat and bow tie.
        vest = cloth & (np.abs(c.x) > np.clip((0.98 - c.y) * 0.62, 0.03, 1))
        c.paint(vest * 1.0, (26, 26, 32), 0.2, 24)
        for side in (-1, 1):
            c.paint(
                c.ridge([(side * 0.3, 0.6), (side * 0.03, 0.97)], 0.075, 0.05, 0.5), (34, 34, 42)
            )
            collar = c.ridge([(side * 0.19, 0.47), (side * 0.05, 0.62)], 0.055, 0.075, 0.4)
            c.paint(collar, (246, 246, 242))
            wing = (
                (np.abs(c.y - 0.64) < (side * c.x) * 0.55 + 0.012)
                & (side * c.x > 0)
                & (side * c.x < 0.15)
            )
            c.put(
                np.where(wing, 0.16 - (side * c.x) * 0.2 + fine * 0.003, EMPTY),
                (132, 20, 36),
                0.35,
                30,
            )
        c.put(c.ellipsoid(0, 0.64, 0.11, 0.035, 0.04, 0.09), (112, 16, 30), 0.3, 30)
        for y in (0.78, 0.9):
            c.put(
                c.ellipsoid(0.0, y, c.z.max() * 0 - 0.02, 0.018, 0.018, 0.05),
                (228, 188, 92),
                0.6,
                40,
            )
    else:
        for side in (-1, 1):
            collar = c.ridge(
                [(side * 0.21, 0.5), (side * 0.11, 0.66), (0.0, 0.73)], 0.05, 0.055, 0.3
            )
            c.paint(collar * cloth, shade_of(person.shirt, 1.16))
    return c


def head(person, look, size, nose=True):
    """The head without eyes, brows or mouth, facing the front."""
    c = Canvas(size)
    skin, hair = look.skin, look.hair
    fine = noise(size, max(2, size // 190), 5)
    broad = noise(size, size // 14, 9)

    # Adult proportions: the eyes halfway down, a long face and a full jaw.
    for side in (-1, 1):
        ear = c.ellipsoid(
            side * 0.35 * (0.96 + 0.04 * person.width), -0.05, -0.06, 0.06, 0.115, 0.13
        )
        c.put(ear, shade_of(skin, 0.96), 0.12, 16, 1.0)
        c.paint(c.oval(side * 0.365, -0.045, 0.027, 0.062, 0.5) * 0.45, shade_of(skin, 0.62))
    c.put(c.ellipsoid(0, -0.19, 0.0, 0.355, 0.43, 0.41), skin, 0.14, 18, 1.0)
    jaw = 0.325 * person.width
    c.put(c.ellipsoid(0, 0.03, 0.02, jaw, 0.41, 0.38), skin, 0.14, 18, 1.0, 0.11)
    for side in (-1, 1):  # The angles of the jaw.
        corner = c.ellipsoid(side * 0.15 * person.width, 0.18, -0.06, 0.13, 0.16, 0.31)
        c.put(corner, skin, 0.14, 18, 1.0, 0.18)
    chin = c.ellipsoid(0, 0.29, -0.04, 0.19 * person.width, 0.14, 0.38)
    c.put(chin, skin, 0.14, 18, 1.0, 0.2)
    shape = c.z.copy()

    eye_y = -0.13
    for side in (-1, 1):  # Sockets, brow and cheekbones.
        x = side * 0.14
        c.raise_by(-0.045 * np.exp(-(((c.x - x) / 0.08) ** 2 + ((c.y - eye_y) / 0.055) ** 2)))
        c.raise_by(
            0.026 * np.exp(-(((c.x - x) / 0.11) ** 2 + ((c.y - eye_y + 0.095) / 0.038) ** 2))
        )
        c.raise_by(
            0.024 * np.exp(-(((c.x - side * 0.21) / 0.085) ** 2 + ((c.y - 0.02) / 0.065) ** 2))
        )

    for side in (-1, 1):  # A stronger brow, and hollows under the cheekbones.
        brow_ridge = ((c.x - side * 0.13) / 0.12) ** 2 + ((c.y - eye_y + 0.075) / 0.03) ** 2
        c.raise_by(0.03 * person.heavy * np.exp(-brow_ridge))
        hollow = ((c.x - side * 0.2) / 0.07) ** 2 + ((c.y - 0.13) / 0.08) ** 2
        c.raise_by(-0.03 * person.heavy * np.exp(-hollow))

    # Skin colour: uneven, warmer on cheeks and nose.
    on_skin = c.skin
    c.colour *= (1 + on_skin * (broad * 0.02 + fine * 0.012))[..., None]
    blush = (214, 96, 84)
    for side in (-1, 1):
        c.paint(c.oval(side * 0.2, 0.06, 0.11, 0.1, 0.9) * 0.15 * on_skin, blush)
    c.paint(c.oval(0, 0.08, 0.065, 0.065, 0.9) * 0.14 * on_skin, blush)
    if person.freckles:
        dots = (noise(size, max(2, size // 150), 21) > 0.62) * c.oval(0, 0.0, 0.3, 0.11, 0.6)
        c.paint(dots * person.freckles * on_skin, shade_of(skin, 0.68))
    if person.stubble:
        beard = c.oval(0, 0.29, 0.27, 0.18, 0.5) * (1 - c.oval(0, 0.21, 0.14, 0.05, 0.4))
        c.paint(beard * (0.75 + 0.25 * fine) * person.stubble * on_skin, shade_of(hair, 1.3))

    for side in (-1, 1):  # The faint lines from nose to mouth that children lack.
        d, _ = c.along([(side * 0.078, 0.09), (side * 0.13, 0.165), (side * 0.145, 0.225)])
        c.paint(np.clip(1 - d / 0.016, 0, 1) * 0.22 * on_skin, shade_of(skin, 0.68))

    if person.age:
        age_lines(c, person, skin, on_skin, eye_y)
    facial = facial_hair(c, person, look, fine)

    if nose:
        c.ridge([(0, -0.125), (0, 0.0), (0, 0.075)], 0.056, 0.048)
        c.raise_by(0.06 * np.exp(-((c.x / 0.046) ** 2 + ((c.y - 0.077) / 0.036) ** 2)))
        for side in (-1, 1):
            x = side * 0.054
            c.raise_by(0.034 * np.exp(-(((c.x - x) / 0.028) ** 2 + ((c.y - 0.092) / 0.025) ** 2)))
            c.paint(c.oval(side * 0.035, 0.12, 0.022, 0.01, 0.4) * 0.8, shade_of(skin, 0.36))

    add_hair(c, person, look, shape, fine)
    if person.grey:
        silver(c, person, facial, fine)
    return c


def age_lines(c, person, skin, on_skin, eye_y):
    """Bags, crow's feet, creases on the forehead and deeper lines round the mouth."""
    age, dark = person.age, shade_of(skin, 0.66)
    for side in (-1, 1):
        bag = c.oval(side * 0.14, eye_y + 0.078, 0.085, 0.022, 0.6)
        c.paint(bag * 0.2 * age * on_skin, shade_of(skin, 0.72))
        puff = ((c.x - side * 0.14) / 0.08) ** 2 + ((c.y - eye_y - 0.062) / 0.02) ** 2
        c.raise_by(0.012 * age * np.exp(-puff))
        for k in (-1, 0, 1):  # Crow's feet fanning out from the corner of the eye.
            line = [(side * 0.222, eye_y + 0.012 * k), (side * 0.29, eye_y + 0.05 * k - 0.008)]
            d, _ = c.along(line)
            c.paint(np.clip(1 - d / 0.007, 0, 1) * 0.2 * age * on_skin, dark)
        d, _ = c.along([(side * 0.11, 0.245), (side * 0.128, 0.315)])  # Mouth to chin.
        c.paint(np.clip(1 - d / 0.011, 0, 1) * 0.2 * age * on_skin, dark)
        d, _ = c.along([(side * 0.078, 0.09), (side * 0.13, 0.165), (side * 0.145, 0.225)])
        c.raise_by(-0.012 * age * np.clip(1 - d / 0.02, 0, 1))  # Nose to mouth, deeper.
        c.paint(np.clip(1 - d / 0.016, 0, 1) * 0.16 * age * on_skin, dark)
    for k, y in enumerate((-0.335, -0.292)):  # Forehead.
        arch = y + 0.014 * np.cos(c.x * 7 + k) + 0.05 * c.x**2
        reach = np.clip((0.21 - np.abs(c.x)) / 0.05, 0, 1)
        c.paint(np.clip(1 - np.abs(c.y - arch) / 0.006, 0, 1) * reach * 0.13 * age * on_skin, dark)


def facial_hair(c, person, look, fine):
    """A moustache and a beard. Returns how much of each pixel they cover."""
    covered = np.zeros(c.x.shape, np.float32)
    if not (person.moustache or person.beard):
        return covered
    tone = (
        np.asarray(look.hair, np.float32)
        * (1 + 0.25 * noise(c.size, max(2, c.size // 110), 41))[..., None]
    )
    on_skin = c.skin > 0.5
    if person.beard:  # From the sideburns round the jaw, and up to the lip.
        edge = noise(c.size, max(2, c.size // 40), 13) * 0.012
        line = 0.03 + 0.17 * (1 - np.clip((np.abs(c.x) - 0.08) / 0.25, 0, 1)) ** 1.4 + edge
        covered = np.maximum(covered, np.clip((c.y - line) / 0.014, 0, 1) * on_skin)
        covered *= person.beard
    if person.moustache:
        line = [(-0.125, 0.172), (-0.05, 0.152), (0, 0.158), (0.05, 0.152), (0.125, 0.172)]
        d, _ = c.along(line)
        covered = np.maximum(
            covered, np.clip((0.03 - d) / 0.012, 0, 1) * person.moustache * on_skin
        )
    c.raise_by(covered * 0.012)
    c.paint(covered * 0.95, tone, 0.2, 22)
    return covered


def silver(c, person, facial, fine):
    """Grey in the hair, strongest at the temples, with streaks, and in beard and brows."""
    hairy = ((c.skin < 0.5) & (c.z > EMPTY + 1)) | (facial > 0.3)
    streaks = noise(c.size, c.size // 22, 51)
    temples = np.clip((np.abs(c.x) - 0.12) / 0.24, 0, 1) ** 1.5
    amount = person.grey * (0.04 + 1.15 * temples + 0.3 * streaks * (0.3 + temples))
    tone = np.asarray((196, 196, 202), np.float32) * (1 + 0.16 * fine)[..., None]
    c.paint(np.clip(amount, 0, 1) * hairy * 0.9, tone)


def add_hair(c, person, look, shape, fine):
    size, hair, style = c.size, look.hair, person.style
    crown = 0.09 if style == "slick" else -0.04
    flow = np.arctan2(c.x - crown, c.y + 0.86)
    wobble = noise(size, size // 18, 31)
    strands = np.sin(flow * 95 + wobble * 5) * 0.55 + np.sin(flow * 41 + fine * 2) * 0.45
    before = c.z.copy()
    off = c.x / 0.36

    if style == "curls":
        rng = np.random.default_rng(4)
        for _ in range(230):
            angle = rng.uniform(math.pi * 0.93, math.pi * 2.07)
            reach = rng.uniform(0.6, 1.08)
            x = math.cos(angle) * 0.37 * reach
            y = -0.21 + math.sin(angle) * 0.43 * reach
            if y > -0.36 and abs(x) < 0.3:
                continue
            z = 0.12 + 0.3 * max(0.0, 1 - reach**2) ** 0.5 + rng.uniform(-0.04, 0.05)
            r = rng.uniform(0.042, 0.065)
            c.put(
                c.ellipsoid(x, y, z, r, r, r * 0.8), shade_of(hair, rng.uniform(0.8, 1.5)), 0.22, 22
            )
    else:
        lift = {"slick": 0.03, "short": 0.028, "bun": 0.035, "bob": 0.055}[style]
        cap = c.ellipsoid(0, -0.2, 0.0, 0.355 + lift, 0.43 + lift, 0.41 + lift)
        line = {
            "slick": -0.44 + 0.17 * np.abs(off) ** 6 + 0.02 * np.cos(off * 9),
            "short": -0.415
            + 0.2 * np.abs(off) ** 8
            + fine * 0.008
            - 0.075 * person.recede * np.exp(-(((np.abs(off) - 0.62) / 0.22) ** 2)),
            "bun": -0.45 + 0.24 * off**4,
            "bob": -0.33 - 0.14 * off + 0.05 * off**2,  # A side-swept fringe.
        }[style]
        region = c.y < line
        if style in ("short", "slick"):
            region |= (np.abs(off) > 0.87) & (c.y < -0.1)
        if style == "bun":
            region |= (np.abs(off) > 0.86) & (c.y < -0.05)
        if style == "bob":
            # The sides open around the face and tuck in towards the chin.
            opening = 0.92 - 0.2 * np.clip((c.y + 0.1) / 0.35, 0, 1) + 0.006 * strands
            region = (c.y < line + 0.014 * strands) | (
                (np.abs(off) > opening)
                & (c.y < 0.24 + 0.24 * person.long + 0.03 * wobble + 0.014 * np.sin(c.y * 30))
            )
            curtain = c.ellipsoid(
                0, -0.1 + 0.2 * person.long, -0.02, 0.45, 0.53 + 0.3 * person.long, 0.4
            )
            cap = np.maximum(cap, curtain)
        else:
            region = region | (c.y < line + 0.007 * strands)
        # Thin the hair towards its edges so it doesn't end in a step.
        depth = blur(region.astype(np.float32), size // 45)
        thinning = (1 - np.clip(depth * 1.6 - 0.6, 0, 1)) * 0.09
        cap = np.where(
            region & (cap > EMPTY + 1), cap - thinning + strands * 0.007 + wobble * 0.01, EMPTY
        )
        cap = np.where((cap > before - 0.02) | (before <= EMPTY + 1), cap, EMPTY)
        tones = np.asarray(hair, np.float32) * (1 + 0.28 * strands + 0.2 * wobble)[..., None]
        here = (cap > EMPTY + 1) & (cap > c.z - 0.02)
        c.z = np.where(here, np.maximum(cap, c.z), c.z)
        c.colour = np.where(here[..., None], tones, c.colour)
        c.shine = np.where(here, 0.3, c.shine)
        c.gloss = np.where(here, 26.0, c.gloss)
        c.skin = np.where(here, 0.0, c.skin)
        if style == "bun":
            knot = c.ellipsoid(0, -0.64, 0.02, 0.15, 0.12, 0.19)
            swirl = np.sin(np.arctan2(c.y + 0.64, c.x) * 9 + np.hypot(c.x, c.y + 0.64) * 60)
            c.put(knot + swirl * 0.008, shade_of(hair, 1.15), 0.32, 26)
        if style == "slick":  # A parting.
            d, _ = c.along([(0.13, -0.45), (0.17, -0.62)])
            c.paint(np.clip((0.008 - d) / 0.006, 0, 1) * 0.55, shade_of(look.skin, 0.7))


def light(c):
    """Turn the height field into colours. Returns (rgb, coverage)."""
    solid = c.z > EMPTY + 1
    step = 2 * ZOOM / c.size
    floor = -0.45
    z = np.where(solid, c.z, floor).astype(np.float32)
    soft = blur(z, max(1, c.size // 320))
    gy, gx = np.gradient(soft, step)
    gx, gy = np.clip(gx, -5, 5), np.clip(gy, -5, 5)
    normal = np.stack([-gx, -gy, np.ones_like(z)], axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)

    def unit(x, y, z_):
        v = np.array([x, y, z_], np.float32)
        return v / np.linalg.norm(v)

    key = unit(-0.5, -0.62, 0.62)
    ndl = normal @ key
    wrap = 0.25 + 0.3 * c.skin
    diffuse = np.clip((ndl + wrap) / (1 + wrap), 0, 1)

    # Cast shadows: walk towards the light and see whether anything is in the way.
    flat = math.hypot(key[0], key[1])
    rows, cols = np.indices(z.shape)
    shadow = np.zeros_like(z)
    for n in range(1, 30):
        reach = n * 0.011
        dx = int(round(key[0] / flat * reach / step))
        dy = int(round(key[1] / flat * reach / step))
        other = soft[np.clip(rows + dy, 0, c.size - 1), np.clip(cols + dx, 0, c.size - 1)]
        above = other - (soft + key[2] / flat * reach)
        shadow = np.maximum(shadow, np.clip(above / 0.035, 0, 1) * (1 - n / 45))
    shadow = blur(shadow, max(1, c.size // 110))

    ambient = np.clip(1 - np.maximum(blur(z, c.size // 34) - z, 0) * 3.4, 0.55, 1)
    base = c.colour / 255
    lit = base * (
        np.array([0.40, 0.39, 0.42], np.float32)
        + (diffuse * (1 - 0.62 * shadow))[..., None] * np.array([0.78, 0.71, 0.62], np.float32)
    )
    lit *= ambient[..., None]
    fill = np.clip(normal @ unit(0.8, 0.1, 0.45), 0, 1)
    lit += base * fill[..., None] * np.array([0.10, 0.13, 0.19], np.float32)
    # Light scattering under the skin warms the shaded side.
    lit += base * (c.skin * (1 - diffuse) * 0.16)[..., None] * np.array([1.0, 0.3, 0.2], np.float32)
    half = unit(key[0], key[1], key[2] + 1)
    spec = np.clip(normal @ half, 0, 1) ** c.gloss * c.shine * (1 - 0.7 * shadow)
    lit += spec[..., None] * np.array([1.0, 0.95, 0.88], np.float32)
    rim = np.clip(1 - normal[..., 2], 0, 1) ** 2 * np.clip(
        normal[..., 0] * 0.9 - normal[..., 1] * 0.4, 0, 1
    )
    lit += rim[..., None] * np.array([0.34, 0.45, 0.62], np.float32) * 0.75
    lit = np.clip(lit, 0, 1)
    lit = lit * lit * (3 - 2 * lit) * 0.35 + lit * 0.65  # A touch of contrast.
    return (lit * 255).astype(np.float32), solid.astype(np.float32)


def shrink(values, factor):
    h, w = values.shape[0] // factor, values.shape[1] // factor
    return values.reshape(h, factor, w, factor, *values.shape[2:]).mean(axis=(1, 3))


def finish(rgb, cover):
    """Average down to the layer's size, weighting colours by coverage to keep edges clean."""
    alpha = shrink(cover, SMOOTH)
    colour = shrink(rgb * cover[..., None], SMOOTH) / np.maximum(alpha, 1e-6)[..., None]
    return np.clip(colour, 0, 255), np.clip(alpha, 0, 1)


def outline(colour, alpha, strength=0.55):
    """A fine dark line round the edge, so the shape stays clear when small."""
    grown = alpha
    for axis in (0, 1):
        grown = np.maximum.reduce([grown, np.roll(grown, 1, axis), np.roll(grown, -1, axis)])
    edge = np.clip(grown - alpha, 0, 1) * strength
    total = alpha + edge
    ink = np.array([22, 14, 16], np.float32)
    colour = (colour * alpha[..., None] + ink * edge[..., None]) / np.maximum(total, 1e-6)[
        ..., None
    ]
    return colour, total


def rgba(colour, alpha):
    return np.dstack([colour, alpha * 255]).astype(np.uint8)


def layers(name, style=""):
    """The still layer, the head and the nose, each as an RGBA array."""
    people, faces = STYLES[style]
    person, look = people[name], faces[name]
    size = SOURCE_SIZE[
        "seat" if name != "dealer" else "dealer_hires" if style == "hires" else "dealer"
    ]
    big = size * SMOOTH

    top = head(person, look, big)
    top_rgb, top_cover = light(top)
    bare_rgb, bare_cover = light(head(person, look, big, nose=False))
    nose_colour, nose_alpha = finish(top_rgb, top_cover)
    changed = np.abs(shrink(top_rgb - bare_rgb, SMOOTH)).max(axis=2)
    around = top.oval(0, 0.0, 0.115, 0.17, 0.15)
    nose_alpha = np.clip(blur((changed > 4).astype(np.float32), 3) * 1.6, 0, 1) * shrink(
        around, SMOOTH
    )
    head_colour, head_alpha = outline(*finish(bare_rgb, bare_cover))

    still = body(person, look, big)
    rgb, cover = light(still)
    # The head's soft shadow on the neck and collar.
    drop = np.roll(np.roll(top_cover, big // 22, axis=0), big // 40, axis=1)
    rgb = rgb * (1 - 0.34 * blur(drop, big // 30))[..., None]
    if name != "dealer":
        glow = np.clip(1 - np.hypot(still.x + 0.25, still.y + 0.35) / 1.6, 0, 1)
        behind = np.asarray(person.backdrop, np.float32) * (0.45 + 1.0 * glow)[..., None]
        rgb = rgb * cover[..., None] + behind * (1 - cover[..., None])
        cover = np.ones_like(cover)

    return (
        rgba(*finish(rgb, cover)),
        rgba(head_colour, head_alpha),
        rgba(nose_colour, nose_alpha),
    )


def render(job):
    name, style = job
    sheet = np.ascontiguousarray(np.concatenate(layers(name, style), axis=1))
    height, width = sheet.shape[:2]
    image = pygame.image.frombuffer(sheet.tobytes(), (width, height), "RGBA")
    pygame.image.save(image, OUT / style / f"{name}.png")
    return name


if __name__ == "__main__":
    arguments = sys.argv[1:]
    style = "classic" if "--classic" in arguments else "hires" if "--hires" in arguments else ""
    names = [a for a in arguments if not a.startswith("--")]
    names = names or (["dealer"] if style == "hires" else list(PEOPLE))
    (OUT / style).mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=min(len(names), os.cpu_count() or 2)) as pool:
        for name in pool.map(render, [(name, style) for name in names]):
            print("rendered", name)
