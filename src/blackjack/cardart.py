"""Cards drawn in code, so no image files or their licences are needed."""

import functools

import pygame

from .cards import Card

SIZE = (73, 98)
SCALE = 4  # Draw large, then shrink, for smooth edges.
WHITE, EDGE = (252, 252, 248), (40, 40, 40)
RED, BLACK = (200, 20, 40), (25, 25, 30)
GOLD, ROYAL = (230, 185, 60), (45, 70, 160)

# Pip positions as fractions of the card.
LEFT, MID, RIGHT = 0.32, 0.5, 0.68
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


def suit_shape(surface, suit, centre, size):
    """Draw a suit symbol. Few fonts have them, so they are shapes."""
    x, y = centre
    ink = colour(suit)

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


def _blank():
    width, height = SIZE[0] * SCALE, SIZE[1] * SCALE
    surface = pygame.Surface((width, height), pygame.SRCALPHA)
    pygame.draw.rect(surface, WHITE, (0, 0, width, height), border_radius=6 * SCALE)
    pygame.draw.rect(surface, EDGE, (0, 0, width, height), SCALE, border_radius=6 * SCALE)
    return surface


@functools.cache
def face(card: Card):
    surface = _blank()
    width, height = surface.get_size()
    index = pygame.font.Font(None, 22 * SCALE).render(card.rank, True, colour(card.suit))
    corner = pygame.Surface((17 * SCALE, 31 * SCALE), pygame.SRCALPHA)
    corner.blit(index, index.get_rect(midtop=(corner.get_width() / 2, SCALE)))
    suit_shape(corner, card.suit, (corner.get_width() / 2, 23 * SCALE), 11 * SCALE)
    surface.blit(corner, (2 * SCALE, 3 * SCALE))
    surface.blit(pygame.transform.rotate(corner, 180), (width - 19 * SCALE, height - 34 * SCALE))

    if card.rank == "A":
        suit_shape(surface, card.suit, (width / 2, height / 2), 36 * SCALE)
    elif card.rank in PIPS:
        for x, y in PIPS[card.rank]:
            suit_shape(surface, card.suit, (x * width, y * height), 12 * SCALE)
    else:
        _court(surface, card)
    return pygame.transform.smoothscale(surface, SIZE)


def _court(surface, card):
    width, height = surface.get_size()
    frame = pygame.Rect(0, 0, 37 * SCALE, 72 * SCALE)
    frame.center = (width // 2, height // 2)
    pygame.draw.rect(surface, (250, 232, 180), frame)
    pygame.draw.rect(surface, ROYAL, frame, 2 * SCALE)
    # A crown for the king and queen, a cap for the jack.
    left, top, right = frame.left + 6 * SCALE, frame.top + 6 * SCALE, frame.right - 6 * SCALE
    base = top + 15 * SCALE
    peaks = {"K": 3, "Q": 5, "J": 1}[card.rank]
    step = (right - left) / peaks
    crown = [(left, base)]
    for n in range(peaks):
        crown += [(left + step * n, top + 5 * SCALE), (left + step * (n + 0.5), top)]
    crown += [(right, top + 5 * SCALE), (right, base)]
    pygame.draw.polygon(surface, GOLD, crown)
    pygame.draw.polygon(surface, ROYAL, crown, SCALE)
    letter = pygame.font.Font(None, 40 * SCALE).render(card.rank, True, colour(card.suit))
    surface.blit(letter, letter.get_rect(center=(width / 2, height / 2 + 3 * SCALE)))
    suit_shape(surface, card.suit, (width / 2, frame.bottom - 13 * SCALE), 15 * SCALE)


@functools.cache
def back():
    surface = _blank()
    width, height = surface.get_size()
    inner = surface.get_rect().inflate(-10 * SCALE, -10 * SCALE)
    pygame.draw.rect(surface, (170, 25, 45), inner, border_radius=4 * SCALE)
    surface.set_clip(inner)
    for offset in range(-height, width + height, 9 * SCALE):
        pygame.draw.line(surface, WHITE, (offset, 0), (offset + height, height), SCALE)
        pygame.draw.line(surface, WHITE, (offset, 0), (offset - height, height), SCALE)
    surface.set_clip(None)
    pygame.draw.rect(surface, GOLD, inner, 2 * SCALE, border_radius=4 * SCALE)
    return pygame.transform.smoothscale(surface, SIZE)
