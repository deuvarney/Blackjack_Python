"""The dealer and the computer players: portraits that move, blink and react.

Still layers are rendered ahead of time by tools/render_avatars.py. The eyes, brows and mouth
are drawn here, so every movement can ease from one pose to the next.
"""

import functools
import math
import random
import sys
from typing import NamedTuple

import pygame

from . import assets, ui


class Persona(NamedTuple):
    name: str
    sheet: str  # The layers in assets/avatars.
    classic: bool = False  # The first portraits (assets/avatars/classic), without portraits_v2.


PEOPLE = {
    "right_out": Persona("Ruby", "ruby"),
    "right_in": Persona("Max", "max"),
    "left_in": Persona("Iris", "iris"),
    "left_out": Persona("Sam", "sam"),
}
DEALER = Persona("Dealer", "dealer")
CLASSIC_PEOPLE = {seat: persona._replace(classic=True) for seat, persona in PEOPLE.items()}
CLASSIC_DEALER = DEALER._replace(classic=True)


class Face(NamedTuple):
    skin: tuple
    hair: tuple
    eyes: tuple
    lips: tuple
    brow: float = 1.0  # Thickness.
    lashes: float = 0.5
    glasses: bool = False
    age: float = 0.0  # Heavier lids and lines under the eyes, 0 to 1.
    grey: float = 0.0  # How silver the brows are, 0 to 1.


# The classic portraits: young, smooth faces.
CLASSIC_FACES = {
    "dealer": Face((206, 154, 120), (38, 28, 24), (96, 62, 40), (168, 100, 92), 1.1, 0.35),
    "ruby": Face((232, 184, 156), (132, 52, 30), (64, 128, 108), (188, 72, 80), 0.8, 1.0),
    "max": Face((160, 108, 76), (28, 20, 18), (84, 52, 32), (140, 76, 68), 1.25, 0.3, True),
    "iris": Face((218, 168, 134), (34, 24, 30), (96, 68, 52), (184, 84, 96), 0.85, 0.9),
    "sam": Face((112, 74, 54), (16, 12, 12), (76, 48, 30), (128, 70, 66), 1.1, 0.4),
}
# The current ones: grown up, with lines, grey and stronger features.
FACES = {
    "dealer": Face(
        (200, 150, 118), (46, 40, 40), (88, 64, 44), (150, 92, 86), 1.2, 0.2, age=0.8, grey=0.7
    ),
    "ruby": Face(
        (228, 180, 150), (150, 60, 34), (70, 120, 100), (176, 84, 84), 0.9, 0.6, age=0.45, grey=0.1
    ),
    "max": Face(
        (150, 102, 72), (34, 28, 26), (70, 46, 30), (126, 72, 64), 1.3, 0.2, True, 0.7, 0.5
    ),
    "iris": Face(
        (214, 166, 136), (52, 42, 48), (92, 70, 56), (170, 84, 96), 0.95, 0.5, age=0.6, grey=0.6
    ),
    "sam": Face(
        (104, 70, 52), (24, 20, 20), (66, 44, 28), (120, 68, 62), 1.15, 0.25, age=0.55, grey=0.3
    ),
}

# How each expression sets the face.
NEUTRAL = dict(inner=0.0, outer=0.0, curve=0.008, open=0.0, lid=1.0, wide=1.0, skew=0.0, up=0.0,
               wink=0.0, teeth=1.0, lean=0.0)  # fmt: skip
EXPRESSIONS = {
    "neutral": {},
    "smile": dict(curve=0.038, lid=0.84, wide=1.1),
    "grin": dict(curve=0.042, open=0.052, lid=0.68, wide=1.18, outer=-0.008),
    "surprised": dict(
        inner=-0.04, outer=-0.034, open=0.075, lid=1.3, wide=0.66, curve=-0.004, teeth=0.0
    ),
    "frown": dict(inner=0.028, outer=-0.006, curve=-0.032, lid=0.86),
    "think": dict(skew=1.0, up=1.0, curve=-0.004, wide=0.86, lean=3.5),
    "wink": dict(curve=0.034, lid=0.9, wide=1.1, wink=1.0, lean=-2.5),
}
IDLE = ("neutral", "neutral", "neutral", "smile", "smile", "wink", "think", "surprised")
DEALER_IDLE = ("neutral", "neutral", "neutral", "smile")

SIZE, DEALER_SIZE = 84, 122  # On screen.
# The layers are this big, so that moves of a fraction of a screen pixel still show.
SOURCE_SIZE = {"seat": SIZE * 3, "dealer": DEALER_SIZE * 2, "dealer_hires": DEALER_SIZE * 3}
ZOOM, DOWN = 0.82, 0.02  # How the sculpture is framed.
EYE_Y, MOUTH_Y, PIVOT_Y = -0.13, 0.215, 0.34
# How quickly each part of a pose follows: the eyes dart, the head is heavier.
# Now and then a player leans in, and their head comes out of the frame.
CROP = 231  # Of the 252 pixel layers: what the circle shows.
MARGIN = 20  # Screen pixels the head may reach beyond the circle.
LEAN_EVERY, LEAN_FOR = (9.0, 20.0), 1.7  # Seconds.
OUT_AT_REST = 0.85  # With portraits_v2 the head is always out of its frame, this far.
EXCITED = ("smile", "grin", "surprised")  # Reactions that make them lean in at once.
STIFFNESS = dict(pop=7.5, gaze=11.0, lid=18.0, wink=18.0, yaw=5.5, lean=5.0, tilt=5.0)


def blink_amount(age):
    """How far shut the eyes are, 0 to 1, this many seconds into a blink."""
    if not 0 < age < 0.22:
        return 0.0
    share = age / 0.08 if age < 0.08 else 1 - (age - 0.08) / 0.14
    return share * share * (3 - 2 * share)


class Mood:
    """What one face is doing right now."""

    def __init__(self, seed, idle=IDLE, rest=0.0):
        """rest is how far out of its frame a head stays when not leaning in (0 to 1)."""
        self.rest = rest
        self.rng = random.Random(seed)  # Its own, so faces never change the deal.
        self.idle = idle
        self.phase = self.rng.uniform(0, math.tau)
        self.expression, self.gaze = "neutral", 0
        self.change_at = self.rng.uniform(1.0, 3.0)
        self.blink_at = self.rng.uniform(0.5, 3.0)
        self.last = None
        self.pose, self.speed = {}, {}
        self.lean_at = self.rng.uniform(2.0, LEAN_EVERY[1])
        self.lean_until = 0.0
        self.reaction = None

    def update(self, now, mood=None, look=None, calm=False):
        """The pose at this moment. mood and look override the idle expression and gaze. calm
        stops the fidgeting: no drifting, breathing, blinking, idle faces or leaning in. Faces
        still answer what happens at the table."""
        if now >= self.change_at:
            self.expression = self.rng.choice(self.idle)
            self.gaze = self.rng.choice((-1, 0, 0, 1))
            self.change_at = now + self.rng.uniform(1.8, 4.5)
        if now >= self.blink_at + 0.25:
            self.blink_at = now + self.rng.uniform(1.5, 4.5)
        idle = "neutral" if calm else self.expression
        target = {**NEUTRAL, **EXPRESSIONS[mood or idle]}
        gaze = 0 if calm and look is None else self.gaze if look is None else look
        drift = 0.0 if calm else now * 0.55 + self.phase
        target["gaze"] = float(gaze)
        target["yaw"] = gaze * 0.75 + (0.0 if calm else 0.3 * math.sin(drift))
        target["tilt"] = 0.0 if calm else 1.8 * math.sin(drift * 1.3 + 1.0)
        if mood != self.reaction and mood in EXCITED:
            self.lean_until = now + LEAN_FOR
        self.reaction = mood
        if now >= self.lean_at and not calm:
            self.lean_until = now + LEAN_FOR
            self.lean_at = now + self.rng.uniform(*LEAN_EVERY)
        target["pop"] = 1.0 if now < self.lean_until else self.rest
        passed = None if self.last is None else now - self.last
        self.last = now
        if passed is None or passed > 0.5:  # The first frame, or a long gap.
            self.pose, self.speed = target, dict.fromkeys(target, 0.0)
        else:
            self._follow(target, passed)
        return {
            **self.pose,
            "blink": 0.0 if calm else blink_amount(now - self.blink_at),
            "breath": 0.0 if calm else math.sin(now * 1.6 + self.phase),
        }

    def _follow(self, target, passed):
        """Critically damped springs: every change starts and ends gently."""
        steps = max(1, math.ceil(passed / 0.02))
        step = passed / steps
        for name, goal in target.items():
            stiff = STIFFNESS.get(name, 11.0)
            value, speed = self.pose[name], self.speed[name]
            for _ in range(steps):
                speed += (stiff * stiff * (goal - value) - 2 * stiff * speed) * step
                value += speed * step
            self.pose[name], self.speed[name] = value, speed


@functools.cache
def layers(persona):
    """The still layer, the head and the nose."""
    folder = assets.ASSETS / "avatars" / ("classic" if persona.classic else "")
    # The dealer is the biggest face, so the one to show soft on a large high density screen. The
    # browser never draws that big (WEB_MAX_SCALE), so it keeps the lighter sheet.
    if persona.sheet == "dealer" and not persona.classic and sys.platform != "emscripten":
        folder = folder / "hires"
    sheet = pygame.image.load(folder / f"{persona.sheet}.png").convert_alpha()
    size = sheet.get_height()
    return tuple(sheet.subsurface((n * size, 0, size, size)) for n in range(3))


class _Pen:
    """Draws on a layer in the sculpture's coordinates."""

    def __init__(self, surface, shift, size=None, origin=(0, 0)):
        """size is the whole layer's, when surface is only the part starting at origin."""
        self.surface, self.size = surface, size or surface.get_width()
        self.shift, self.origin = shift, origin

    def length(self, distance):
        return distance / ZOOM / 2 * self.size

    def point(self, x, y):
        return (
            ((x + self.shift) / ZOOM + 1) / 2 * self.size - self.origin[0],
            ((y - DOWN) / ZOOM + 1) / 2 * self.size - self.origin[1],
        )

    def shape(self, colour, points):
        pygame.draw.polygon(self.surface, colour, [self.point(*p) for p in points])

    def ribbon(self, colour, line, thickness):
        """A stroke along line that can change width: thickness goes with each point."""
        above = [(x, y - t / 2) for (x, y), t in zip(line, thickness, strict=True)]
        below = [(x, y + t / 2) for (x, y), t in zip(line, thickness, strict=True)]
        self.shape(colour, above + below[::-1])

    def dot(self, colour, x, y, radius):
        pygame.draw.circle(self.surface, colour, self.point(x, y), self.length(radius))


ACROSS = [n / 8 - 1 for n in range(17)]  # -1 to 1.


def _eye(pen, face, side, pose):
    shut = max(pose["blink"], pose["wink"] if side > 0 else 0.0)
    opening = max(0.0, pose["lid"] * (1 - shut))
    cx, half, tall = side * 0.14, 0.072, 0.034 * opening * (1 - 0.14 * face.age)
    arch = [max(0.0, 1 - u * u) ** 0.7 for u in ACROSS]
    sag = 0.016 * max(0.0, 1 - opening)  # A closed eye curves down.
    top = [
        (cx + half * u, EYE_Y - tall * 0.95 * a + sag * a)
        for u, a in zip(ACROSS, arch, strict=True)
    ]
    bottom = [
        (cx + half * u, EYE_Y + tall * 0.85 * a + sag * a)
        for u, a in zip(ACROSS, arch, strict=True)
    ]
    skin = face.skin
    if tall > 0.004:
        area = pygame.Rect(0, 0, pen.length(half * 2) + 6, pen.length(0.2))
        area.center = pen.point(cx, EYE_Y)
        eye = pygame.Surface(area.size, pygame.SRCALPHA)
        eye.fill((238, 234, 230))
        inner = _Pen(eye, pen.shift, pen.size, area.topleft)
        x, y = cx + pose["gaze"] * 0.019, EYE_Y - pose["up"] * 0.015
        inner.dot(ui.mix(face.eyes, ui.BLACK, 0.6), x, y, 0.031)
        inner.dot(face.eyes, x, y, 0.025)
        inner.dot((12, 8, 8), x, y, 0.014)
        inner.dot((255, 255, 255), x - 0.01, y - 0.009, 0.007)
        lidded = [(px, py + 0.01) for px, py in top]
        inner.shape((168, 150, 150), top + lidded[::-1])  # The lid's shadow.
        mask = pygame.Surface(area.size, pygame.SRCALPHA)
        almond = _Pen(mask, pen.shift, pen.size, area.topleft)
        almond.shape((255, 255, 255, 255), top + bottom[::-1])
        eye.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        pen.surface.blit(eye, area)
        pen.ribbon(ui.mix(skin, ui.BLACK, 0.3), bottom, [0.008 * a for a in arch])
    heavy = 0.009 + 0.01 * face.lashes
    lash = ui.mix(face.hair, ui.BLACK, 0.55)
    pen.ribbon(lash, top, [0.005 + heavy * a for a in arch])
    crease = [(x, y - 0.028 - 0.004 * face.age) for x, y in top]
    pen.ribbon(
        ui.mix(skin, ui.BLACK, 0.24), crease, [0.01 * (1 + 0.6 * face.age) * a for a in arch]
    )


def _brow(pen, face, side, pose):
    inner, outer = pose["inner"], pose["outer"]
    if side < 0:  # Thinking raises one eyebrow.
        inner, outer = inner - 0.032 * pose["skew"], outer - 0.03 * pose["skew"]
    ends = [(0.055, -0.21 + inner), (0.14, -0.246 + (inner + outer) / 2), (0.245, -0.214 + outer)]
    line, width = [], []
    for n in range(11):
        t = n / 10
        (ax, ay), (bx, by), (cx, cy) = ends
        x = (1 - t) ** 2 * ax + 2 * t * (1 - t) * bx + t * t * cx
        y = (1 - t) ** 2 * ay + 2 * t * (1 - t) * by + t * t * cy
        line.append((side * x, y))
        width.append(0.029 * face.brow * (1 - 0.6 * t))
    tone = ui.mix(ui.mix(face.hair, ui.BLACK, 0.1), (178, 178, 184), face.grey * 0.3)
    pen.ribbon(tone, line, width)
    pen.dot(tone, *line[0], width[0] / 2.2)


def _mouth(pen, face, pose):
    half = 0.132 * pose["wide"]
    full = 0.8 + 0.3 * face.lashes  # Lip thickness.
    middle = [max(0.0, 1 - u * u) for u in ACROSS]
    xs = [0.014 * pose["skew"] + half * u for u in ACROSS]
    seam = [
        MOUTH_Y - pose["curve"] * (u * u - 0.35) * 1.5 - pose["skew"] * u * 0.012 for u in ACROSS
    ]
    opened = max(0.0, pose["open"])
    top = [y - opened * 0.3 * m for y, m in zip(seam, middle, strict=True)]
    low = [y + opened * 0.85 * m for y, m in zip(seam, middle, strict=True)]
    bow = [1 - 0.22 * math.exp(-((u / 0.18) ** 2)) for u in ACROSS]
    upper = [
        (x, y - 0.026 * full * m**0.6 * b) for x, y, m, b in zip(xs, top, middle, bow, strict=True)
    ]
    lower = [(x, y + 0.035 * full * m**0.8) for x, y, m in zip(xs, low, middle, strict=True)]
    top, low = list(zip(xs, top, strict=True)), list(zip(xs, low, strict=True))
    pen.shape(ui.mix(face.lips, ui.BLACK, 0.18), upper + top[::-1])
    pen.shape(face.lips, low + lower[::-1])
    pen.ribbon(
        ui.mix(face.lips, ui.WHITE, 0.3),
        [(x, y + 0.02 * m) for (x, y), m in zip(low, middle, strict=True)],
        [0.008 * m**3 for m in middle],
    )
    if opened > 0.003:
        pen.shape((54, 18, 22), top + low[::-1])
        show = 0.026 * min(1.0, opened / 0.04) * max(0.0, pose["teeth"])
        teeth = [(x, y + show * m**0.3) for (x, y), m in zip(top, middle, strict=True)]
        pen.shape((232, 226, 214), top[2:-2] + teeth[2:-2][::-1])
    ink = ui.mix(face.lips, ui.BLACK, 0.55)
    pen.ribbon(ink, top, [0.006 + 0.004 * m for m in middle])
    for end in (top[0], top[-1]):
        pen.dot(ink, *end, 0.008)


def _glasses(pen):
    frame = (26, 24, 30)
    for side in (-1, 1):
        cx = side * 0.145
        corner, far = pen.point(cx - 0.115, EYE_Y - 0.082), pen.point(cx + 0.115, EYE_Y + 0.082)
        rim = pygame.Rect(corner, (far[0] - corner[0], far[1] - corner[1]))
        pygame.draw.ellipse(pen.surface, frame, rim, max(2, round(pen.length(0.016))))
        shine = [(cx - 0.074, EYE_Y - 0.01), (cx - 0.03, EYE_Y - 0.05)]
        pen.ribbon((214, 228, 250), shine, [0.008, 0.008])
        arm = [(cx + side * 0.11, EYE_Y - 0.008), (side * 0.352, EYE_Y - 0.028)]
        pen.ribbon(frame, arm, [0.016, 0.016])
    bridge = [(-0.04, EYE_Y - 0.022), (0, EYE_Y - 0.04), (0.04, EYE_Y - 0.022)]
    pen.ribbon(frame, bridge, [0.015] * 3)


def _figure(persona, pose, pop=0.0):
    """The still layer, and the head in this pose with where it goes on it."""
    still, head, nose = layers(persona)
    face = (CLASSIC_FACES if persona.classic else FACES)[persona.sheet]
    size = still.get_width()
    unit = size / 2 / ZOOM  # Pixels for one unit of the sculpture.
    turn, breath = pose["yaw"], pose["breath"]

    top = head.copy()
    # Features move further than the head's outline, the nose furthest: it reads as turning.
    top.blit(nose, (round(turn * 0.05 * unit), 0))
    pen = _Pen(top, turn * 0.036)
    for side in (-1, 1):
        _eye(pen, face, side, pose)
        _brow(pen, face, side, pose)
    _mouth(pen, face, pose)
    if face.glasses:
        _glasses(pen)

    angle = pose["tilt"] + pose["lean"]
    grow = 1 + 0.27 * pop  # About the neck, so leaning in also raises the head.
    turned = pygame.transform.rotozoom(top, angle, grow)
    pivot = pygame.math.Vector2(0, (PIVOT_Y - DOWN) * unit)  # The neck, from the middle.
    middle = pygame.math.Vector2(size / 2, size / 2) + pivot - (pivot * grow).rotate(-angle)
    middle += (turn * 0.022 * unit, breath * 0.009 * unit - pop * 0.045 * unit)
    return still, turned, turned.get_rect(center=(round(middle.x), round(middle.y)))


def compose(persona, pose):
    """One picture of a character in this pose, at the size of the layers."""
    still, head, spot = _figure(persona, pose)
    picture = still.copy()
    picture.blit(head, spot)
    return picture


def _disc(surface, centre, radius):
    pygame.draw.circle(surface, (255, 255, 255, 255), centre, radius)


@functools.lru_cache(maxsize=8)
def _circle(size):
    big = pygame.Surface((size * 4, size * 4), pygame.SRCALPHA)
    _disc(big, (size * 2, size * 2), size * 2)
    return pygame.transform.smoothscale(big, (size, size))


@functools.lru_cache(maxsize=200)
def _window(reach, scale=1.0):
    """Where the head may show: the circle, and above its middle out to reach units."""
    width, height = round((SIZE + 2 * MARGIN) * scale), round((SIZE + MARGIN) * scale)
    big = pygame.Surface((width * 4, height * 4), pygame.SRCALPHA)
    centre = (width * 2, (MARGIN + SIZE / 2) * scale * 4)
    big.set_clip((0, 0, width * 4, centre[1]))
    _disc(big, centre, reach * scale * 4)
    big.set_clip(None)
    _disc(big, centre, SIZE * scale * 2)
    return pygame.transform.smoothscale(big, (width, height))


@functools.lru_cache(maxsize=32)
def _ring(colour, scale):
    size, out = SIZE * scale, round((SIZE + 12) * scale)
    big = pygame.Surface((out * 4, out * 4), pygame.SRCALPHA)
    middle = (out * 2, out * 2)
    line = round(3 * scale * 4)
    pygame.draw.circle(big, (24, 18, 14), middle, size * 2 + 16 * scale, line)
    pygame.draw.circle(big, colour, middle, size * 2 + 8 * scale, line)
    return pygame.transform.smoothscale(big, (out, out))


_LATEST = {}  # The picture last made for each person, and what it was made from.


def _remembered(kind, persona, pose, scale, make):
    """make(), unless the same person was last drawn in this very pose at this size. A face that
    holds still, or moves too little to show, is then not drawn again. Only the latest picture
    is kept for each person, so sizes that are no longer used do not pile up."""
    key = (scale, tuple(pose.items()))
    kept = _LATEST.get((kind, persona))
    if kept and kept[0] == key:
        return kept[1]
    picture = make()
    _LATEST[kind, persona] = (key, picture)
    return picture


def parts(persona, pose, scale=1.0):
    """A player at scale: the round background, and the head to lay over its frame. The head's
    picture is MARGIN units wider than the circle on each side and above."""
    return _remembered("parts", persona, pose, scale, lambda: _parts(persona, pose, scale))


def _parts(persona, pose, scale):
    pop = max(0.0, min(1.0, pose["pop"]))
    still, head, spot = _figure(persona, pose, pop)
    size = round(SIZE * scale)
    left = (still.get_width() - CROP) // 2
    behind = pygame.transform.smoothscale(still.subsurface((left, 0, CROP, CROP)), (size, size))
    behind.blit(_circle(size), (0, 0), special_flags=pygame.BLEND_RGBA_MIN)

    edge = round(MARGIN * CROP / SIZE)  # The margin, in the layers' pixels.
    canvas = pygame.Surface((CROP + 2 * edge, CROP + edge), pygame.SRCALPHA)
    canvas.blit(head, spot.move(edge - left, edge))
    window = _window(round((SIZE / 2 + MARGIN * pop) * 2) / 2, scale)
    front = pygame.transform.smoothscale(canvas, window.get_size())
    front.blit(window, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return behind, front


def portrait(persona, pose, scale=1.0):
    """The picture at scale, without a frame. The dealer is cut out."""
    return _remembered("portrait", persona, pose, scale, lambda: _portrait(persona, pose, scale))


def _portrait(persona, pose, scale):
    if persona == DEALER:
        size = round(DEALER_SIZE * scale)
        return pygame.transform.smoothscale(compose(persona, pose), (size, size))
    behind, front = parts(persona, pose, scale)
    picture = pygame.Surface(front.get_size(), pygame.SRCALPHA)
    picture.blit(behind, (round(MARGIN * scale),) * 2)
    picture.blit(front, (0, 0))
    return picture


def cast(persona, pose, scale, front):
    """The head's shadow for the picture just made, kept as long as the picture is."""
    return _remembered("cast", persona, pose, scale, lambda: _cast(front, scale))


def _cast(front, scale):
    """The soft shadow the head throws when it comes forward."""
    size = front.get_size()
    shade = front.copy()
    shade.fill((0, 0, 0, 150), special_flags=pygame.BLEND_RGBA_MULT)
    blur = max(2, round(4 * scale))
    small = pygame.transform.smoothscale(shade, (size[0] // blur, size[1] // blur))
    return pygame.transform.smoothscale(small, size)


def draw(canvas, persona, centre, pose, ring):
    """A computer player. The frame stays put and the person moves inside it, or out of it."""
    x, y = centre
    canvas.shadow((x - SIZE / 2, y - SIZE / 2 + 6, SIZE, SIZE), SIZE // 2, 140, 10)
    behind, front = parts(persona, pose, canvas.scale)
    canvas.blit(behind, (x - SIZE // 2, y - SIZE // 2))
    canvas.place(_ring(ring, canvas.scale), center=centre)
    spot = (x - SIZE // 2 - MARGIN, y - SIZE // 2 - MARGIN)
    pop = pose["pop"]
    if pop > 0.02:
        shade = cast(persona, pose, canvas.scale, front)
        shade.set_alpha(round(255 * min(1.0, pop)))
        canvas.blit(shade, (spot[0] + 3, spot[1] + 5))
    canvas.blit(front, spot)


def draw_dealer(canvas, x, bottom, pose, persona=DEALER, zoom=1.0):
    """The dealer stands behind the table. zoom makes them smaller for a short table."""
    canvas.place(portrait(persona, pose, canvas.scale * zoom), midbottom=(x, bottom))
