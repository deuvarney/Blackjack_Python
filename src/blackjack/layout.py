"""Where things go on the table. Two shapes: the 4:3 table the game was drawn for, and a shorter
one for wide screens such as a phone held sideways.

Units are the table's own, as everywhere (see canvas.py). Both are 1024 wide, so only the
heights differ; the wide one has smaller cards and tighter rows so that the controls and text come
out larger on a screen that is much wider than it is tall.
"""

from typing import NamedTuple


class Layout(NamedTuple):
    name: str
    size: tuple  # Of the whole table, in units.
    rail: tuple  # x, y, width, height of the table's outer edge.
    dealer_y: int  # The top of the dealer's cards.
    player_y: int
    card_zoom: float  # Cards are this much of their full size.
    bot_scale: float  # Of a computer player's cards, on top of card_zoom.
    shelf_y: int  # The top of the shoe and the discards.
    bar_y: int  # The row of controls under the table.
    bet_y: int  # The middle of the betting circle.
    banner_y: int  # Where "place your bet" is announced.
    result_y: int  # Where results and other announcements go: between the hands.
    cheer_y: int  # Where the confetti starts.
    dealer_zoom: float  # The dealer's portrait.
    lettering_y: int
    seats: dict
    menu: tuple
    compact: bool


STANDARD = Layout(
    "standard",
    (1024, 768),
    (14, 110, 996, 570),
    160,
    404,
    1.0,
    0.8,
    176,
    702,
    618,
    478,
    371,
    420,
    1.0,
    312,
    {
        "left_out": (130, 454),
        "left_in": (250, 532),
        "right_in": (774, 532),
        "right_out": (894, 454),
    },
    (202, 100, 620, 584),
    False,
)

COMPACT = Layout(
    "compact",
    (1024, 570),
    (14, 80, 996, 414),
    117,
    299,
    0.68,
    0.68,
    122,
    510,
    444,
    340,
    275,
    300,
    0.72,
    156,
    {
        "left_out": (170, 346),
        "left_in": (280, 366),
        "right_in": (744, 366),
        "right_out": (854, 346),
    },
    (12, 18, 1000, 534),
    True,
)

WIDE_FROM = 1.7  # Window width over height. The 4:3 table is 1.33, a phone sideways over 2.


def for_shape(width, height, wide=True):
    """The layout that suits a window of this shape."""
    if wide and height > 0 and width / height >= WIDE_FROM:
        return COMPACT
    return STANDARD
