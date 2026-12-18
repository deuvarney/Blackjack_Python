"""The room, the table, and the furniture on it, drawn with a little depth."""

import functools
import math
import random

import pygame

from . import assets, ui
from .themes import THEMES

RAIL = pygame.Rect(14, 110, 996, 570)  # Outside edge of the padded rail.
RAIL_WIDTH, TRIM, DEPTH = 28, 5, 14
TOP_RADIUS, BOTTOM_RADIUS = 46, 250
CREAM, EDGE = (240, 236, 222), (176, 168, 148)


def _rounded(surface, colour, rect, inset, scale, width=0):
    """The table's outline, inset from the rail's outside edge."""
    area = rect.inflate(-2 * inset * scale, -2 * inset * scale)
    top, bottom = max(4, TOP_RADIUS - inset) * scale, max(4, BOTTOM_RADIUS - inset) * scale
    pygame.draw.rect(
        surface,
        colour,
        area,
        width,
        border_top_left_radius=top,
        border_top_right_radius=top,
        border_bottom_left_radius=bottom,
        border_bottom_right_radius=bottom,
    )
    return area


def _arc_text(surface, words, size, colour, middle, radius, scale, weight="SemiBold"):
    """Print words along a gentle smile whose lowest point is at middle."""
    font = assets.font(size * scale, weight)
    spacing = 1.5 * scale
    widths = [font.size(letter)[0] + spacing for letter in words]
    cx, cy = middle[0] * scale, (middle[1] - radius) * scale
    travelled = -sum(widths) / 2
    for letter, width in zip(words, widths, strict=True):
        angle = (travelled + width / 2) / (radius * scale)
        travelled += width
        image = pygame.transform.rotozoom(font.render(letter, True, colour), math.degrees(angle), 1)
        spot = (cx + math.sin(angle) * radius * scale, cy + math.cos(angle) * radius * scale)
        surface.blit(image, image.get_rect(center=spot))


def _felt(size, theme):
    """Cloth, lit from above."""
    small = pygame.Surface((200, 120))
    edge, lit = THEMES[theme].felt
    small.fill(edge)
    for step in range(60):
        share = step / 59
        width, height = 330 * (1 - share) + 30, 210 * (1 - share) + 18
        area = pygame.Rect(0, 0, width, height)
        area.center = (100, 48)
        pygame.draw.ellipse(small, ui.mix(edge, lit, share**0.8), area)
    return pygame.transform.smoothscale(small, size).convert_alpha()


def _noise(rng, strength, size=128):
    """A tile of light and dark specks."""
    data = bytearray()
    for _ in range(size * size):
        value = rng.random() * 2 - 1
        shade = 255 if value > 0 else 0
        data += bytes((shade, shade, shade, int(abs(value) * strength * (0.6 if shade else 1))))
    return pygame.image.frombuffer(bytes(data), (size, size), "RGBA")


def _grain(screen_size, mask, strength, cell, seed):
    """Grain over the masked area. It is made at screen size, so shrinking can't blur it."""
    tile = _noise(random.Random(seed), strength)
    if cell > 1:
        tile = pygame.transform.scale(tile, (tile.get_width() * cell, tile.get_height() * cell))
    layer = pygame.Surface(screen_size, pygame.SRCALPHA)
    for x in range(0, screen_size[0], tile.get_width()):
        for y in range(0, screen_size[1], tile.get_height()):
            layer.blit(tile, (x, y))
    layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return layer


def _weave(screen_size, mask):
    """The fine diagonal threads of the cloth."""
    layer = pygame.Surface(screen_size, pygame.SRCALPHA)
    width, height = screen_size
    for offset in range(-height, width + height, 4):
        pygame.draw.line(layer, (0, 0, 0, 20), (offset, 0), (offset + height, height))
        pygame.draw.line(layer, (255, 255, 255, 9), (offset, 0), (offset - height, height))
    layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return layer


def rail_points(gap):
    """Points spaced evenly round the middle of the rail."""
    inset = RAIL_WIDTH // 2
    area = RAIL.inflate(-2 * inset, -2 * inset)
    top, bottom = TOP_RADIUS - inset, BOTTOM_RADIUS - inset
    corners = (  # Centre, radius and first angle, going clockwise from the top left.
        ((area.left + top, area.top + top), top, math.pi),
        ((area.right - top, area.top + top), top, math.pi * 1.5),
        ((area.right - bottom, area.bottom - bottom), bottom, 0.0),
        ((area.left + bottom, area.bottom - bottom), bottom, math.pi * 0.5),
    )
    path = []
    for (x, y), radius, start in corners:
        for step in range(25):
            angle = start + step / 24 * math.pi / 2
            path.append((x + math.cos(angle) * radius, y + math.sin(angle) * radius))
    path.append(path[0])
    lengths = [math.dist(a, b) for a, b in zip(path, path[1:], strict=False)]
    count = round(sum(lengths) / gap)
    spacing = sum(lengths) / count
    points, covered, segment = [], 0.0, 0
    for n in range(count):
        while covered + lengths[segment] < n * spacing:
            covered += lengths[segment]
            segment += 1
        share = (n * spacing - covered) / lengths[segment]
        a, b = path[segment], path[segment + 1]
        points.append((round(a[0] + (b[0] - a[0]) * share), round(a[1] + (b[1] - a[1]) * share)))
    return points


def _soften(surface, factor):
    """Blur by shrinking and growing again."""
    size = surface.get_size()
    small = (max(1, size[0] // factor), max(1, size[1] // factor))
    return pygame.transform.smoothscale(pygame.transform.smoothscale(surface, small), size)


def _room(size, theme):
    """What is behind the table: lamps out of focus, and a pool of light for the dealer."""
    look = THEMES[theme]
    room = pygame.Surface(size)
    room.blit(ui.gradient(size, *look.room), (0, 0))
    lamps = pygame.Surface(size)
    rng = random.Random(4)
    for n in range(70):
        spot = (rng.uniform(0, size[0]), rng.triangular(-20, RAIL.y + 60, 30))
        colour = ui.mix(ui.BLACK, look.lights[n % len(look.lights)], rng.uniform(0.12, 0.45))
        pygame.draw.circle(lamps, colour, spot, rng.uniform(4, 16))
    room.blit(_soften(lamps, 5), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    halo = pygame.Surface(size)
    pygame.draw.ellipse(halo, ui.mix(ui.BLACK, look.accent, 0.3), (size[0] / 2 - 130, 0, 260, 190))
    room.blit(_soften(halo, 40), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    return room


def _tubes(table, theme):
    """Neon: a line of light and the glow around it."""
    for colour, inset in zip(THEMES[theme].neon, (RAIL_WIDTH + 2, 2), strict=False):
        bloom = pygame.Surface(table.get_size())
        _rounded(bloom, ui.mix(ui.BLACK, colour, 0.9), RAIL, inset - 3, 1, width=7)
        for factor in (4, 12):
            table.blit(_soften(bloom, factor), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        line = pygame.Surface((table.get_width() * 2, table.get_height() * 2), pygame.SRCALPHA)
        rail = pygame.Rect(RAIL.x * 2, RAIL.y * 2, RAIL.w * 2, RAIL.h * 2)
        _rounded(line, ui.mix(colour, ui.WHITE, 0.35), rail, inset - 1, 2, width=4)
        table.blit(pygame.transform.smoothscale(line, table.get_size()), (0, 0))


@functools.cache
def backdrop(size, theme="classic"):
    """The room and the table. Drawn once, at twice the size for smooth edges."""
    look = THEMES[theme]
    scale = 2
    big = pygame.Surface((size[0] * scale, size[1] * scale), pygame.SRCALPHA)
    big.blit(pygame.transform.smoothscale(_room(size, theme), big.get_size()), (0, 0))
    rail = pygame.Rect(RAIL.x * scale, RAIL.y * scale, RAIL.w * scale, RAIL.h * scale)

    cast = pygame.Surface(big.get_size(), pygame.SRCALPHA)
    for spread in range(14, 0, -2):
        _rounded(cast, (0, 0, 0, 18), rail.move(0, (DEPTH + 8) * scale), -spread, scale)
    big.blit(cast, (0, 0))
    for drop in range(DEPTH, 0, -1):  # The side of the table.
        _rounded(
            big,
            ui.mix(
                ui.mix(look.leather[0], look.leather[1], 0.2), ui.BLACK, 0.2 + 0.5 * drop / DEPTH
            ),
            rail.move(0, drop * scale),
            0,
            scale,
        )

    for step in range(RAIL_WIDTH):  # Padded leather: a rounded profile, lit from above.
        roll = math.sin(math.pi * (step + 0.5) / RAIL_WIDTH)
        colour = ui.mix(*look.leather, roll**2 * (1 - 0.35 * step / RAIL_WIDTH))
        _rounded(big, colour, rail, step, scale)
    _rounded(big, look.stitch, rail, 7, scale, width=scale)  # Highlight and stitching.
    _rounded(big, ui.mix(look.stitch, ui.BLACK, 0.15), rail, RAIL_WIDTH - 5, scale, width=scale)

    _rounded(big, look.trim[0], rail, RAIL_WIDTH, scale)
    _rounded(big, look.trim[1], rail, RAIL_WIDTH + 1, scale)
    felt_area = rail.inflate(-2 * (RAIL_WIDTH + TRIM) * scale, -2 * (RAIL_WIDTH + TRIM) * scale)
    mask = pygame.Surface(big.get_size(), pygame.SRCALPHA)
    _rounded(mask, (255, 255, 255, 255), rail, RAIL_WIDTH + TRIM, scale)
    cloth = _felt(felt_area.size, theme)
    cloth.blit(mask, (0, 0), felt_area, special_flags=pygame.BLEND_RGBA_MIN)
    big.blit(cloth, felt_area)

    shade = pygame.Surface(big.get_size(), pygame.SRCALPHA)  # The rail's shadow on the felt.
    for step in range(16):
        _rounded(
            shade, (0, 0, 0, 90 - step * 5), rail, RAIL_WIDTH + TRIM + step, scale, width=scale * 2
        )
    big.blit(shade, (0, 0))

    tray = pygame.Rect(362 * scale, 141 * scale, 300 * scale, 15 * scale)  # The dealer's chips.
    pygame.draw.rect(big, (18, 14, 12), tray.inflate(10 * scale, 7 * scale), 0, 8 * scale)
    pygame.draw.rect(big, (112, 86, 56), tray.inflate(10 * scale, 7 * scale), scale, 8 * scale)
    colours = list(ui.CHIP_COLOURS.values())
    for column in range(10):
        colour = colours[(column * 2 + column // 3) % 3]
        for n in range(8 - column % 3):
            x = tray.x + (column * 30 + 2 + n * 3) * scale
            pygame.draw.rect(big, colour, (x, tray.y, 2 * scale, tray.h), 0, scale)
    table = pygame.transform.smoothscale(big, size)

    felt_mask = pygame.Surface(size, pygame.SRCALPHA)
    _rounded(felt_mask, (255, 255, 255, 255), RAIL, RAIL_WIDTH + TRIM + 1, 1)
    pygame.draw.rect(felt_mask, (0, 0, 0, 0), (357, 138, 310, 21))  # Not over the chip tray.
    table.blit(_weave(size, felt_mask), (0, 0))
    table.blit(_grain(size, felt_mask, 34, 1, 1), (0, 0))
    table.blit(_grain(size, felt_mask, 16, 3, 2), (0, 0))
    leather = pygame.Surface(size, pygame.SRCALPHA)
    _rounded(leather, (255, 255, 255, 255), RAIL, 1, 1)
    _rounded(leather, (0, 0, 0, 0), RAIL, RAIL_WIDTH - 1, 1)
    table.blit(_grain(size, leather, 28, 2, 3), (0, 0))

    gloss = pygame.Surface(size)  # The lamps reflected along the top of the rail.
    pygame.draw.ellipse(gloss, (74, 66, 62), (RAIL.x + 60, RAIL.y - 1, RAIL.w - 120, 22))
    gloss = _soften(gloss, 9)
    gloss.blit(leather, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    table.blit(gloss, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    _tubes(table, theme)
    edges = pygame.Surface(size, pygame.SRCALPHA)  # Darker towards the sides of the screen.
    for x in range(110):
        shade = (0, 0, 0, round(120 * (1 - x / 110) ** 2))
        pygame.draw.line(edges, shade, (x, 0), (x, size[1]))
        pygame.draw.line(edges, shade, (size[0] - 1 - x, 0), (size[0] - 1 - x, size[1]))
    table.blit(edges, (0, 0))
    return table.convert()


@functools.cache
def printed_rules(size, mode, theme="classic"):
    """The lettering on the felt, as its own layer so it can be left off."""
    scale = 2
    layer = pygame.Surface((size[0] * scale, size[1] * scale), pygame.SRCALPHA)
    betting = mode == "betting"
    title = "BLACKJACK PAYS 3 TO 2" if betting else "BLACKJACK WINS"
    middle = size[0] / 2
    look = THEMES[theme]
    _arc_text(layer, title, 21, look.title, (middle, 366), 1300, scale, "Bold")
    rule = "Dealer stands on all 17s" + ("  ·  Insurance pays 2 to 1" if betting else "")
    _arc_text(layer, rule, 13, look.rules, (middle, 393), 1330, scale)
    layer = pygame.transform.smoothscale(layer, size)
    layer.fill((255, 255, 255, 190), special_flags=pygame.BLEND_RGBA_MULT)  # Worn into the cloth.
    return layer


def _block(screen, front, depth, back, cut=None):
    """A stack of cards seen from the front right: depth grows with the number of cards."""
    rise = depth * 0.6
    top = [
        front.topleft,
        (front.x + depth, front.y - rise),
        (front.right + depth, front.y - rise),
        front.topright,
    ]
    side = [
        front.topright,
        (front.right + depth, front.y - rise),
        (front.right + depth, front.bottom - rise),
        front.bottomright,
    ]
    screen.blit(ui.shadow((front.w + round(depth), front.h), 8, 130), (front.x - 4, front.y + 4))
    pygame.draw.polygon(screen, CREAM, top)
    pygame.draw.polygon(screen, EDGE, side)
    for step in range(3, int(depth), 3):  # Card edges.
        x, y = step, step * 0.6
        pygame.draw.line(
            screen, (202, 196, 180), (front.x + x, front.y - y), (front.right + x, front.y - y)
        )
        pygame.draw.line(
            screen,
            (140, 132, 114),
            (front.right + x, front.y - y),
            (front.right + x, front.bottom - y),
        )
    if cut is not None and 0 <= cut <= depth:
        y = cut * 0.6
        points = [
            (front.x + cut, front.y - y),
            (front.right + cut, front.y - y),
            (front.right + cut, front.bottom - y),
        ]
        pygame.draw.lines(screen, (255, 204, 40), False, points, 3)
    screen.blit(back, front)


def shoe(screen, back, remaining, size, cut):
    """remaining, size and cut are card counts. The yellow cut card shows in the stack."""
    front = pygame.Rect(866, 176, 66, 92)
    per_card = 34 / size
    depth = 4 + remaining * per_card
    holder = pygame.Rect(front.x - 8, front.bottom - 14, front.w + 16, 24)
    _block(
        screen, front, depth, pygame.transform.smoothscale(back, front.size), depth - cut * per_card
    )
    screen.blit(ui.panel(holder.size, 7, (60, 44, 36), (22, 14, 12), (168, 132, 72)), holder)
    ui.text(screen, "SHOE", 11, ui.GOLD, "Bold", center=holder.center)
    ui.text(screen, f"{remaining} cards", 11, (200, 230, 214), center=(front.centerx + 8, 292))


def discards(screen, back, count, size):
    front = pygame.Rect(78, 176, 66, 92)
    tray = front.inflate(14, 14)
    screen.blit(ui.panel(tray.size, 10, (0, 0, 0), (10, 10, 10), (170, 186, 180), 90), tray)
    if count:
        _block(screen, front, 3 + count * 34 / size, pygame.transform.smoothscale(back, front.size))
    ui.text(screen, "DISCARDS", 11, (200, 230, 214), center=(front.centerx + 4, 292))


def bet_spot(screen, centre, active=False, size=(112, 56)):
    area = pygame.Rect((0, 0), size)
    area.center = centre
    colour = (255, 214, 102) if active else (196, 170, 96)
    shade = pygame.Surface(area.size, pygame.SRCALPHA)
    pygame.draw.ellipse(shade, (0, 0, 0, 80), shade.get_rect().inflate(-6, -4))
    screen.blit(shade, area)
    pygame.draw.ellipse(screen, colour, area, 2)
    pygame.draw.ellipse(screen, colour, area.inflate(-12, -9), 1)
