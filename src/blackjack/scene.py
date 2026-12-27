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
    """The table's outline, inset from the rail's outside edge. rect is already in pixels."""
    area = rect.inflate(round(-2 * inset * scale), round(-2 * inset * scale))
    top = round(max(4, TOP_RADIUS - inset) * scale)
    bottom = round(max(4, BOTTOM_RADIUS - inset) * scale)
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
    font = assets.font(round(size * scale), weight)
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


def _weave(screen_size, mask, scale):
    """The fine diagonal threads of the cloth."""
    layer = pygame.Surface(screen_size, pygame.SRCALPHA)
    width, height = screen_size
    gap, thread = max(4, round(4 * scale)), max(1, round(scale))
    for offset in range(-height, width + height, gap):
        for shade, end in (((0, 0, 0, 20), offset + height), ((255, 255, 255, 9), offset - height)):
            pygame.draw.line(layer, shade, (offset, 0), (end, height), thread)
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
    lamps = pygame.transform.gaussian_blur(lamps, 3)
    room.blit(lamps, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    halo = pygame.Surface(size)
    pygame.draw.ellipse(halo, ui.mix(ui.BLACK, look.accent, 0.3), (size[0] / 2 - 130, 0, 260, 190))
    room.blit(_soften(halo, 40), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    return room


def _rail(scale):
    return pygame.Rect(*(round(value * scale) for value in RAIL))


@functools.lru_cache(maxsize=4)
def _glows(theme):
    """The light around the neon. It has no detail, so it is made small and stretched."""
    small = (RAIL.right // 2 + 8, RAIL.bottom // 2 + 16)
    glows = []
    for colour, inset in zip(THEMES[theme].neon, (RAIL_WIDTH + 2, 2), strict=False):
        bloom = pygame.Surface(small)
        _rounded(bloom, ui.mix(ui.BLACK, colour, 0.9), _rail(0.5), inset - 3, 0.5, width=4)
        glows.append([pygame.transform.gaussian_blur(bloom, radius) for radius in (2, 5)])
    return small, glows


def _tubes(table, theme, scale):
    """Neon: a line of light and the glow around it."""
    small, glows = _glows(theme)
    stretched = (round(small[0] * 2 * scale), round(small[1] * 2 * scale))
    for (colour, inset), glow in zip(
        zip(THEMES[theme].neon, (RAIL_WIDTH + 2, 2), strict=False), glows, strict=False
    ):
        for soft in glow:
            soft = pygame.transform.smoothscale(soft, stretched)
            table.blit(soft, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        line = pygame.Surface((table.get_width() * 2, table.get_height() * 2), pygame.SRCALPHA)
        _rounded(
            line,
            ui.mix(colour, ui.WHITE, 0.35),
            _rail(scale * 2),
            inset - 1,
            scale * 2,
            width=round(4 * scale),
        )
        table.blit(pygame.transform.smoothscale(line, table.get_size()), (0, 0))


@functools.lru_cache(maxsize=4)
def backdrop(size, theme="classic", zoom=1.0):
    """The room and the table, zoom times size. Drawn larger, then shrunk, for smooth edges."""
    look = THEMES[theme]
    scale = max(2.0, min(1.25 * zoom, 4.0))  # What it is drawn at before shrinking or growing.
    out = (round(size[0] * zoom), round(size[1] * zoom))
    big = pygame.Surface((round(size[0] * scale), round(size[1] * scale)), pygame.SRCALPHA)
    big.blit(pygame.transform.smoothscale(_room(size, theme), big.get_size()), (0, 0))
    rail = _rail(scale)

    cast = pygame.Surface(big.get_size(), pygame.SRCALPHA)
    for spread in range(14, 0, -2):
        _rounded(cast, (0, 0, 0, 18), rail.move(0, round((DEPTH + 8) * scale)), -spread, scale)
    big.blit(cast, (0, 0))
    for drop in range(DEPTH, 0, -1):  # The side of the table.
        _rounded(
            big,
            ui.mix(
                ui.mix(look.leather[0], look.leather[1], 0.2), ui.BLACK, 0.2 + 0.5 * drop / DEPTH
            ),
            rail.move(0, round(drop * scale)),
            0,
            scale,
        )

    for step in range(RAIL_WIDTH):  # Padded leather: a rounded profile, lit from above.
        roll = math.sin(math.pi * (step + 0.5) / RAIL_WIDTH)
        colour = ui.mix(*look.leather, roll**2 * (1 - 0.35 * step / RAIL_WIDTH))
        _rounded(big, colour, rail, step, scale)
    _rounded(big, look.stitch, rail, 7, scale, width=round(scale))  # Highlight and stitching.
    _rounded(
        big, ui.mix(look.stitch, ui.BLACK, 0.15), rail, RAIL_WIDTH - 5, scale, width=round(scale)
    )

    _rounded(big, look.trim[0], rail, RAIL_WIDTH, scale)
    _rounded(big, look.trim[1], rail, RAIL_WIDTH + 1, scale)
    margin = round(-2 * (RAIL_WIDTH + TRIM) * scale)
    felt_area = rail.inflate(margin, margin)
    mask = pygame.Surface(big.get_size(), pygame.SRCALPHA)
    _rounded(mask, (255, 255, 255, 255), rail, RAIL_WIDTH + TRIM, scale)
    cloth = _felt(felt_area.size, theme)
    cloth.blit(mask, (0, 0), felt_area, special_flags=pygame.BLEND_RGBA_MIN)
    big.blit(cloth, felt_area)

    shade = pygame.Surface(big.get_size(), pygame.SRCALPHA)  # The rail's shadow on the felt.
    for step in range(16):
        _rounded(
            shade,
            (0, 0, 0, 90 - step * 5),
            rail,
            RAIL_WIDTH + TRIM + step,
            scale,
            width=round(scale * 2),
        )
    big.blit(shade, (0, 0))

    if TRAY:
        tray = pygame.Rect(362 * scale, 141 * scale, 300 * scale, 15 * scale)  # Dealer's chips.
        casing = tray.inflate(10 * scale, 7 * scale)
        pygame.draw.rect(big, (18, 14, 12), casing, 0, round(8 * scale))
        pygame.draw.rect(big, (112, 86, 56), casing, round(scale), round(8 * scale))
        colours = list(ui.CHIP_COLOURS.values())[:3]
        for column in range(10):
            colour = colours[(column * 2 + column // 3) % 3]
            for n in range(8 - column % 3):
                x = tray.x + (column * 30 + 2 + n * 3) * scale
                pygame.draw.rect(big, colour, (x, tray.y, 2 * scale, tray.h), 0, round(scale))
    table = pygame.transform.smoothscale(big, out)

    rail = _rail(zoom)
    grain = max(1, round(zoom))  # Grain stays the same size on the table.
    felt_mask = pygame.Surface(out, pygame.SRCALPHA)
    _rounded(felt_mask, (255, 255, 255, 255), rail, RAIL_WIDTH + TRIM + 1, zoom)
    if TRAY:  # Not over the chip tray.
        pygame.draw.rect(
            felt_mask, (0, 0, 0, 0), [round(value * zoom) for value in (357, 138, 310, 21)]
        )
    table.blit(_weave(out, felt_mask, zoom), (0, 0))
    table.blit(_grain(out, felt_mask, 34, grain, 1), (0, 0))
    table.blit(_grain(out, felt_mask, 16, 3 * grain, 2), (0, 0))
    leather = pygame.Surface(out, pygame.SRCALPHA)
    _rounded(leather, (255, 255, 255, 255), rail, 1, zoom)
    _rounded(leather, (0, 0, 0, 0), rail, RAIL_WIDTH - 1, zoom)
    table.blit(_grain(out, leather, 28, max(2, round(1.5 * zoom)), 3), (0, 0))

    gloss = pygame.Surface(out)  # The lamps reflected along the top of the rail.
    shine = (RAIL.x + 60, RAIL.y - 1, RAIL.w - 120, 22)
    pygame.draw.ellipse(gloss, (74, 66, 62), [round(value * zoom) for value in shine])
    gloss = _soften(gloss, round(9 * zoom))
    gloss.blit(leather, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    table.blit(gloss, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    _tubes(table, theme, zoom)
    edges = pygame.Surface(out, pygame.SRCALPHA)  # Darker towards the sides of the screen.
    reach = round(110 * zoom)
    for x in range(reach):
        shade = (0, 0, 0, round(120 * (1 - x / reach) ** 2))
        pygame.draw.line(edges, shade, (x, 0), (x, out[1]))
        pygame.draw.line(edges, shade, (out[0] - 1 - x, 0), (out[0] - 1 - x, out[1]))
    table.blit(edges, (0, 0))
    return table.convert()


LETTERING = pygame.Rect(192, 312, 640, 110)  # Where the printed rules are, on the table.
SHELF_Y = 176  # The top of the shoe and of the discards.
TRAY = True  # The dealer's chips along the top of the table: a short table has no room.


@functools.lru_cache(maxsize=12)
def printed_rules(mode, theme="classic", zoom=1.0, hits_soft_17=False):
    """The lettering on the felt, covering LETTERING, so it can be left off."""
    scale = max(2.0, zoom)
    layer = pygame.Surface(
        (round(LETTERING.w * scale), round(LETTERING.h * scale)), pygame.SRCALPHA
    )
    betting = mode == "betting"
    title = "BLACKJACK PAYS 3 TO 2" if betting else "BLACKJACK WINS"
    middle = LETTERING.w / 2
    look = THEMES[theme]
    _arc_text(layer, title, 21, look.title, (middle, 54), 1300, scale, "Bold")
    dealer = "Dealer hits soft 17" if hits_soft_17 else "Dealer stands on all 17s"
    rule = dealer + ("  ·  Insurance pays 2 to 1" if betting else "")
    _arc_text(layer, rule, 13, look.rules, (middle, 81), 1330, scale)
    layer = pygame.transform.smoothscale(
        layer, (round(LETTERING.w * zoom), round(LETTERING.h * zoom))
    )
    layer.fill((255, 255, 255, 190), special_flags=pygame.BLEND_RGBA_MULT)  # Worn into the cloth.
    return layer


def _block(canvas, front, depth, back, cut=None):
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
    canvas.shadow((front.x + 6, front.y + 14, front.w + round(depth), front.h), 8, 130)
    canvas.polygon(CREAM, top)
    canvas.polygon(EDGE, side)
    for step in range(3, int(depth), 3):  # Card edges.
        x, y = step, step * 0.6
        canvas.line((202, 196, 180), (front.x + x, front.y - y), (front.right + x, front.y - y))
        canvas.line(
            (140, 132, 114), (front.right + x, front.y - y), (front.right + x, front.bottom - y)
        )
    if cut is not None and 0 <= cut <= depth:
        y = cut * 0.6
        points = [
            (front.x + cut, front.y - y),
            (front.right + cut, front.y - y),
            (front.right + cut, front.bottom - y),
        ]
        canvas.lines((255, 204, 40), False, points, 3)
    canvas.blit(pygame.transform.smoothscale(back, canvas.box(front).size), front.topleft)


def shoe(canvas, back, remaining, size, cut):
    """remaining, size and cut are card counts. The yellow cut card shows in the stack."""
    front = pygame.Rect(866, SHELF_Y, 66, 92)
    per_card = 34 / size
    depth = 4 + remaining * per_card
    holder = pygame.Rect(front.x - 8, front.bottom - 14, front.w + 16, 24)
    _block(canvas, front, depth, back, depth - cut * per_card)
    canvas.panel(holder, 7, (60, 44, 36), (22, 14, 12), (168, 132, 72))
    canvas.text("SHOE", 11, ui.GOLD, "Bold", center=holder.center)
    canvas.text(
        f"{remaining} cards", 11, (200, 230, 214), center=(front.centerx + 8, SHELF_Y + 116)
    )


DISCARD_SPOT = pygame.Rect(78, SHELF_Y, 66, 92)  # Where one card would lie: the outline's middle.
DISCARD_DEPTH = 20  # How thick the pile is when every card is in it.


def discard_pile(count, size):
    """(front card, depth) of the pile, placed so that the whole pile, edges and all, is
    centred on the outline and not just its front card."""
    depth = 3 + count * DISCARD_DEPTH / size
    rise = depth * 0.6
    front = pygame.Rect(0, 0, *DISCARD_SPOT.size)
    front.x = round(DISCARD_SPOT.centerx - (front.w + depth) / 2)
    front.y = round(DISCARD_SPOT.centery - (front.h - rise) / 2)
    return front, depth


def discards(canvas, back, count, size):
    full = DISCARD_SPOT.inflate(14 + DISCARD_DEPTH, 14 + round(DISCARD_DEPTH * 0.6))
    canvas.panel(full, 10, (0, 0, 0), (10, 10, 10), (170, 186, 180), 90)
    if count:
        front, depth = discard_pile(count, size)
        _block(canvas, front, depth, back)
    canvas.text(
        "DISCARDS", 11, (200, 230, 214), center=(DISCARD_SPOT.centerx + 4, DISCARD_SPOT.y + 116)
    )


def bet_spot(canvas, centre, active=False, size=(112, 56)):
    area = pygame.Rect((0, 0), size)
    area.center = centre
    colour = (255, 214, 102) if active else (196, 170, 96)
    shade = pygame.Surface(canvas.box(area).size, pygame.SRCALPHA)
    pygame.draw.ellipse(
        shade, (0, 0, 0, 80), shade.get_rect().inflate(-canvas.px(6), -canvas.px(4))
    )
    canvas.blit(shade, area.topleft)
    canvas.ellipse(colour, area, 2)
    canvas.ellipse(colour, area.inflate(-12, -9), 1)


def use_layout(layout):
    """Move the table, the lettering and the piles to the layout's places."""
    global RAIL, LETTERING, SHELF_Y, DISCARD_SPOT, TRAY
    RAIL = pygame.Rect(layout.rail)
    LETTERING = pygame.Rect(192, layout.lettering_y, 640, 110)
    SHELF_Y = layout.shelf_y
    TRAY = not layout.compact
    DISCARD_SPOT = pygame.Rect(78, SHELF_Y, 66, 92)
    printed_rules.cache_clear()
    _glows.cache_clear()
