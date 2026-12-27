"""Small drawing helpers: text, gradients, soft shadows and chips. Results are cached."""

import functools
import math

import pygame

from . import assets

WHITE, BLACK = (244, 245, 240), (0, 0, 0)
MUTED, GOLD, AMBER = (150, 162, 176), (222, 184, 84), (255, 196, 84)
GOOD, BAD = (80, 220, 150), (255, 108, 108)
CHIP_COLOURS = {
    500: (212, 38, 60),
    2_500: (14, 150, 94),
    10_000: (30, 32, 44),
    50_000: (122, 62, 190),  # $500
    250_000: (206, 138, 24),  # $2,500
    1_000_000: (30, 118, 190),  # $10,000
}

SMOOTH = 3  # Shapes are drawn this much larger, then shrunk, for smooth edges.


def mix(a, b, share):
    return tuple(round(x + (y - x) * share) for x, y in zip(a, b, strict=True))


def text(screen, words, size, colour=WHITE, weight="SemiBold", shadow=False, drop=2, **place):
    """Draw words; place is any Rect keyword, such as center=(x, y). drop is the shadow's."""
    font = assets.font(size, weight)
    image = font.render(words, True, colour)
    rect = image.get_rect(**place)
    if shadow:
        under = font.render(words, True, BLACK)
        under.set_alpha(120)
        screen.blit(under, rect.move(0, drop))
    screen.blit(image, rect)
    return rect


def gradient(size, top, bottom):
    surface = pygame.Surface(size, pygame.SRCALPHA)
    width, height = size
    for y in range(height):
        pygame.draw.line(surface, mix(top, bottom, y / max(1, height - 1)), (0, y), (width, y))
    return surface


@functools.lru_cache(maxsize=600)
def panel(size, radius, top, bottom, border=None, alpha=255, edge=2):
    """A rounded rectangle with a vertical gradient. edge is the width of its border."""
    smooth = SMOOTH if size[0] * size[1] < 200_000 else 2  # Big ones are costly to draw.
    big = (size[0] * smooth, size[1] * smooth)
    surface = pygame.Surface(big, pygame.SRCALPHA)
    pygame.draw.rect(surface, (255, 255, 255, alpha), surface.get_rect(), 0, radius * smooth)
    surface.blit(gradient(big, top, bottom), (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    if border:
        pygame.draw.rect(surface, border, surface.get_rect(), edge * smooth, radius * smooth)
    return pygame.transform.smoothscale(surface, size)


@functools.lru_cache(maxsize=600)
def shadow(size, radius, alpha=110, blur=10, soft=7):
    """A soft shadow, blur pixels larger than size on every side. soft is how far it spreads."""
    full = (size[0] + blur * 2, size[1] + blur * 2)
    surface = pygame.Surface(full, pygame.SRCALPHA)
    pygame.draw.rect(surface, (0, 0, 0, alpha), ((blur, blur), size), 0, radius)
    small = (max(1, full[0] // soft), max(1, full[1] // soft))
    return pygame.transform.smoothscale(pygame.transform.smoothscale(surface, small), full)


def _chip_face(r, colour):
    """A chip seen from above, radius r, at drawing size."""
    surface = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
    unit = r / 32  # Line widths are given for a chip of radius 32.

    def ring(shade, share, width=0):
        pygame.draw.circle(surface, shade, (r, r), r * share, round(width * unit))

    ring(mix(colour, BLACK, 0.6), 1.0)
    ring(colour, 0.95)
    for n in range(8):  # Inlaid edge blocks.
        angle = n * math.tau / 8
        points = [
            (r + math.cos(angle + d) * r * share, r + math.sin(angle + d) * r * share)
            for d, share in ((-0.16, 0.95), (0, 0.955), (0.16, 0.95), (0.15, 0.74), (-0.15, 0.74))
        ]
        pygame.draw.polygon(surface, WHITE if n % 2 == 0 else GOLD, points)
    ring(mix(colour, BLACK, 0.45), 0.75)
    ring(GOLD, 0.71)
    ring(mix(colour, BLACK, 0.25), 0.66)
    ring(mix(colour, WHITE, 0.08), 0.6)
    for n in range(24):
        angle = n * math.tau / 24
        spot = (r + math.cos(angle) * r * 0.55, r + math.sin(angle) * r * 0.55)
        pygame.draw.circle(surface, mix(colour, WHITE, 0.55), spot, 1.1 * unit)
    gloss = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)  # A shine across the top.
    pygame.draw.ellipse(gloss, (255, 255, 255, 46), (r * 0.3, r * 0.1, r * 1.4, r * 0.82))
    surface.blit(gloss, (0, 0))
    return surface


@functools.cache
def chip(radius, colour):
    return pygame.transform.smoothscale(_chip_face(radius * 4, colour), (radius * 2, radius * 2))


@functools.cache
def disc(width, colour, label=""):
    """A chip lying on the table, with its thickness, for stacks."""
    smooth = 4
    w, h, thick = width * smooth, round(width * 0.6) * smooth, round(width * 6 / 44) * smooth
    surface = pygame.Surface((w, h + thick), pygame.SRCALPHA)
    dark = mix(colour, BLACK, 0.62)
    pygame.draw.ellipse(surface, dark, (0, thick, w, h))
    pygame.draw.rect(surface, dark, (0, h // 2, w, thick))
    side = mix(colour, BLACK, 0.2)
    pygame.draw.ellipse(surface, side, (smooth, thick - smooth, w - 2 * smooth, h))
    pygame.draw.rect(surface, side, (smooth, h // 2, w - 2 * smooth, thick - smooth))
    for share, long in ((0.1, 0.09), (0.34, 0.12), (0.6, 0.12), (0.84, 0.07)):  # Edge blocks.
        drop = h * (0.5 + 0.5 * math.sin(math.acos(abs((share + long / 2) * 2 - 1))))
        pygame.draw.rect(surface, WHITE, (w * share, drop - smooth, w * long, thick - smooth))
    surface.blit(pygame.transform.smoothscale(_chip_face(w // 2, colour), (w, h)), (0, 0))
    if label:
        words = assets.font(width * smooth // 4, "Bold").render(label, True, WHITE)
        words = pygame.transform.smoothscale(
            words, (words.get_width(), words.get_height() * 7 // 10)
        )
        surface.blit(words, words.get_rect(center=(w / 2, h / 2)))
    return pygame.transform.smoothscale(surface, (width, (h + thick) // smooth))
