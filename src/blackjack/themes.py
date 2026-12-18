"""The looks a player can choose between. Colours only; no drawing."""

from typing import NamedTuple


class Theme(NamedTuple):
    label: str
    felt: tuple  # Cloth colour at the edge, and under the light.
    leather: tuple  # The rail: low and high points of its padding.
    stitch: tuple
    trim: tuple  # The metal edge: shaded and bright.
    room: tuple  # Behind the table: top and bottom.
    title: tuple  # Printed on the felt.
    rules: tuple
    accent: tuple  # The glow around the logo and behind the dealer.
    lights: tuple  # Bulbs round the rail, motes and confetti.
    beams: tuple  # Lamps wandering over the felt.
    neon: tuple = ()  # Glowing tubes: the inner and outer edge of the rail.


THEMES = {
    "neon": Theme(
        "Neon",
        felt=((14, 8, 40), (58, 36, 128)),
        leather=((8, 6, 16), (46, 36, 76)),
        stitch=(104, 80, 168),
        trim=((110, 30, 120), (255, 96, 214)),
        room=((22, 8, 44), (4, 3, 12)),
        title=(255, 120, 220),
        rules=(130, 232, 255),
        accent=(255, 60, 196),
        lights=((255, 60, 196), (60, 224, 255), (168, 96, 255)),
        beams=((255, 40, 180), (30, 200, 255)),
        neon=((255, 60, 196), (40, 214, 255)),
    ),
    "classic": Theme(
        "Classic",
        felt=((5, 54, 40), (30, 140, 96)),
        leather=((20, 13, 11), (92, 62, 46)),
        stitch=(150, 112, 82),
        trim=((128, 96, 40), (232, 196, 104)),
        room=((34, 40, 52), (8, 10, 15)),
        title=(240, 212, 130),
        rules=(206, 236, 220),
        accent=(255, 190, 90),
        lights=((255, 196, 96), (255, 232, 180)),
        beams=((110, 84, 40), (60, 100, 70)),
    ),
    "royale": Theme(
        "Royale",
        felt=((52, 6, 18), (156, 34, 54)),
        leather=((6, 5, 6), (52, 44, 46)),
        stitch=(178, 142, 70),
        trim=((140, 100, 30), (255, 218, 120)),
        room=((54, 14, 24), (10, 3, 6)),
        title=(255, 220, 128),
        rules=(255, 226, 214),
        accent=(255, 200, 80),
        lights=((255, 204, 80), (255, 244, 208), (255, 150, 60)),
        beams=((150, 96, 20), (130, 30, 60)),
        neon=((255, 190, 60), (150, 90, 20)),
    ),
    "aurora": Theme(
        "Aurora",
        felt=((3, 30, 52), (18, 112, 134)),
        leather=((10, 18, 26), (58, 82, 102)),
        stitch=(110, 156, 180),
        trim=((40, 100, 120), (150, 244, 224)),
        room=((6, 30, 46), (3, 6, 14)),
        title=(178, 255, 220),
        rules=(196, 224, 255),
        accent=(70, 240, 190),
        lights=((80, 255, 190), (90, 180, 255), (190, 130, 255)),
        beams=((30, 200, 150), (100, 80, 220)),
        neon=((60, 240, 190), (90, 130, 255)),
    ),
}
