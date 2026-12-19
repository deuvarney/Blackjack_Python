"""Cards drawn in code, so no image files or their licences are needed."""

import functools
import math

import pygame

from . import assets, ui
from .cards import Card

SIZE = (100, 140)
SCALE = 3  # Draw large, then shrink, for smooth edges.
EDGE, WHITE = (120, 122, 128), (255, 255, 253)
RED, BLACK = (204, 24, 52), (24, 26, 34)
GOLD, ROYAL = (222, 180, 74), (38, 54, 118)

# Pip positions as fractions of the card.
LEFT, MID, RIGHT = 0.36, 0.5, 0.66
PIPS = {
    "2": [(MID, 0.22), (MID, 0.78)],
    "3": [(MID, 0.22), (MID, 0.5), (MID, 0.78)],
    "4": [(x, y) for x in (LEFT, RIGHT) for y in (0.22, 0.78)],
    "5": [(x, y) for x in (LEFT, RIGHT) for y in (0.22, 0.78)] + [(MID, 0.5)],
    "6": [(x, y) for x in (LEFT, RIGHT) for y in (0.22, 0.5, 0.78)],
    "7": [(x, y) for x in (LEFT, RIGHT) for y in (0.22, 0.5, 0.78)] + [(MID, 0.36)],
    "8": [(x, y) for x in (LEFT, RIGHT) for y in (0.22, 0.5, 0.78)] + [(MID, 0.36), (MID, 0.64)],
    "9": [(x, y) for x in (LEFT, RIGHT) for y in (0.2, 0.4, 0.6, 0.8)] + [(MID, 0.5)],
    "10": [(x, y) for x in (LEFT, RIGHT) for y in (0.2, 0.4, 0.6, 0.8)] + [(MID, 0.3), (MID, 0.7)],
}


def colour(suit):
    return RED if suit in "HD" else BLACK


def suit_shape(surface, suit, centre, size, ink=None):
    """Draw a suit symbol. Few fonts have them, so they are shapes."""
    x, y = centre
    ink = ink or colour(suit)

    def point(dx, dy):
        return (x + dx * size, y + dy * size)

    def circle(dx, dy, radius):
        pygame.draw.circle(surface, ink, point(dx, dy), radius * size)

    def polygon(*points):
        pygame.draw.polygon(surface, ink, [point(*p) for p in points])

    if suit == "H":
        circle(-0.23, -0.17, 0.27)
        circle(0.23, -0.17, 0.27)
        polygon((-0.48, -0.06), (0, -0.2), (0.48, -0.06), (0, 0.5))
    elif suit == "D":
        polygon((0, -0.52), (0.38, 0), (0, 0.52), (-0.38, 0))
    elif suit == "S":
        circle(-0.23, 0.1, 0.25)
        circle(0.23, 0.1, 0.25)
        polygon((0, -0.52), (0.45, 0.0), (0, 0.15), (-0.45, 0.0))
        polygon((0, 0.05), (0.18, 0.5), (-0.18, 0.5))
    else:
        circle(0, -0.25, 0.23)
        circle(-0.25, 0.1, 0.23)
        circle(0.25, 0.1, 0.23)
        circle(0, 0.03, 0.1)
        polygon((0, 0), (0.18, 0.5), (-0.18, 0.5))


def _blank(k):
    big = (round(SIZE[0] * k), round(SIZE[1] * k))
    surface = pygame.Surface(big, pygame.SRCALPHA)
    pygame.draw.rect(surface, (255, 255, 255, 255), surface.get_rect(), 0, round(9 * k))
    paper = ui.gradient(big, WHITE, (232, 232, 228))
    surface.blit(paper, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    pygame.draw.rect(surface, EDGE, surface.get_rect(), round(k), round(9 * k))
    return surface


def _shrunk(surface, scale):
    return pygame.transform.smoothscale(surface, (round(SIZE[0] * scale), round(SIZE[1] * scale)))


@functools.lru_cache(maxsize=256)
def face(card: Card, scale=1.0):
    """A card's face at scale times SIZE."""
    k = SCALE * scale  # Drawn this much larger than SIZE, then shrunk.
    surface = _blank(k)
    width, height = surface.get_size()
    index = assets.font(round(19 * k), "Bold").render(card.rank, True, colour(card.suit))
    corner = pygame.Surface((round(24 * k), round(40 * k)), pygame.SRCALPHA)
    corner.blit(index, index.get_rect(midtop=(corner.get_width() / 2, -round(3 * k))))
    suit_shape(corner, card.suit, (corner.get_width() / 2, round(31 * k)), round(13 * k))
    surface.blit(corner, (round(2 * k), round(6 * k)))
    surface.blit(
        pygame.transform.rotate(corner, 180), (width - round(26 * k), height - round(46 * k))
    )

    if card.rank == "A":
        pygame.draw.circle(
            surface, (222, 222, 218), (width / 2, height / 2), round(30 * k), round(k)
        )
        suit_shape(surface, card.suit, (width / 2, height / 2), round(42 * k))
    elif card.rank in PIPS:
        for x, y in PIPS[card.rank]:
            suit_shape(surface, card.suit, (x * width, y * height), round(17 * k))
    else:
        _court(surface, card, k)
    return _shrunk(surface, scale)


def _court(surface, card, k):
    width, height = surface.get_size()
    frame = pygame.Rect(0, 0, round(50 * k), round(100 * k))
    frame.center = (width // 2, height // 2)
    tint = (132, 30, 48) if card.suit in "HD" else ROYAL
    surface.blit(
        ui.gradient(frame.size, ui.mix(tint, WHITE, 0.14), ui.mix(tint, BLACK, 0.3)), frame
    )
    pygame.draw.rect(surface, GOLD, frame, round(2 * k))
    pygame.draw.rect(surface, GOLD, frame.inflate(-round(8 * k), -round(8 * k)), round(k))
    # A crown for the king and queen, a cap for the jack.
    left, right = frame.left + round(10 * k), frame.right - round(10 * k)
    top = frame.top + round(10 * k)
    base = top + round(19 * k)
    peaks = {"K": 3, "Q": 5, "J": 1}[card.rank]
    step = (right - left) / peaks
    crown = [(left, base)]
    for n in range(peaks):
        crown += [(left + step * n, top + round(6 * k)), (left + step * (n + 0.5), top)]
    crown += [(right, top + round(6 * k)), (right, base)]
    pygame.draw.polygon(surface, GOLD, crown)
    letter = assets.font(round(34 * k), "Bold").render(card.rank, True, WHITE)
    surface.blit(letter, letter.get_rect(center=(width / 2, height / 2 + round(4 * k))))
    suit_shape(surface, card.suit, (width / 2, frame.bottom - round(17 * k)), round(19 * k), GOLD)


@functools.lru_cache(maxsize=8)
def back(scale=1.0):
    k = SCALE * scale
    surface = _blank(k)
    width, height = surface.get_size()
    inner = surface.get_rect().inflate(-round(12 * k), -round(12 * k))
    pygame.draw.rect(surface, (34, 44, 104), inner, border_radius=round(6 * k))
    surface.set_clip(inner)
    for offset in range(-height, width + height, round(11 * k)):
        pygame.draw.line(surface, (78, 96, 170), (offset, 0), (offset + height, height), round(k))
        pygame.draw.line(surface, (78, 96, 170), (offset, 0), (offset - height, height), round(k))
    surface.set_clip(None)
    pygame.draw.rect(surface, GOLD, inner, round(2 * k), border_radius=round(6 * k))
    middle = (width / 2, height / 2)
    pygame.draw.circle(surface, (34, 44, 104), middle, round(21 * k))
    pygame.draw.circle(surface, GOLD, middle, round(21 * k), round(2 * k))
    suit_shape(surface, "S", middle, round(24 * k), GOLD)
    return _shrunk(surface, scale)


@functools.lru_cache(maxsize=512)
def sized(card, width, scale=1.0):
    """A face, or the back for None, width units wide and drawn at scale."""
    image = face(card, scale) if card else back(scale)
    pixels = round(width * scale)
    if pixels >= image.get_width():
        return image
    return pygame.transform.smoothscale(image, (pixels, round(pixels * SIZE[1] / SIZE[0])))


@functools.lru_cache(maxsize=256)
def tilted(card, width, angle, scale=1.0):
    """A card lying at an angle, as in a fan."""
    return pygame.transform.rotozoom(sized(card, width, scale), angle, 1)


def turned(image, turn, lean=0.24):
    """A card part way through turning over, in perspective. turn goes from 0 to 1;
    pass the back for the first half and the face for the second."""
    angle = turn * math.pi
    squash, tilt = abs(math.cos(angle)), math.sin(angle)
    width, height = image.get_size()
    out = pygame.Surface((width, int(height * (1 + lean)) + 2), pygame.SRCALPHA)
    near = 1 if turn < 0.5 else -1  # Which edge is swinging towards the viewer.
    step = 2
    for x in range(0, width, step):
        across = (x + step / 2) / width * 2 - 1
        tall = max(1, round(height * (1 + lean * tilt * across * near)))
        strip = image.subsurface((x, 0, min(step, width - x), height))
        strip = pygame.transform.scale(strip, (max(1, math.ceil(step * squash)), tall))
        out.blit(strip, (width / 2 + (x - width / 2) * squash, (out.get_height() - tall) / 2))
    if squash < 0.22:  # Nearly edge on: show the thickness of the card.
        top = (out.get_height() - height) / 2
        edge = max(3, round(width * 0.03))
        pygame.draw.line(out, (226, 222, 208), (width / 2, top), (width / 2, top + height), edge)
    light = round(255 * (1 - 0.38 * tilt))
    out.fill((light, light, light, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return out
