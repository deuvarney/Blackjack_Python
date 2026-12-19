"""Drawing in table coordinates at whatever resolution the screen has.

The layout is measured in units of a 1024x768 table. A Canvas turns those into pixels, so
everything is drawn sharp at the real size instead of being stretched afterwards. Images handed
to it are already in pixels: make them `px()` of their size in units.
"""

import pygame

from . import assets, cardart, ui

MIN_SCALE = 0.25  # A window being closed or minimised can report almost no size.
MAX_SCALE = 4.0  # A 5K screen. Beyond that the extra detail is not worth drawing.


class Canvas:
    def __init__(self, surface, size):
        self.size = size  # Of the table, in units.
        self.fit(surface)

    def fit(self, surface):
        """Draw on this surface, as large as fits, in the middle."""
        width, height = self.pixels = surface.get_size()
        self.surface = surface
        fits = min(width / self.size[0], height / self.size[1])
        self.scale = max(MIN_SCALE, min(fits, MAX_SCALE))
        self.area = pygame.Rect(0, 0, self.px(self.size[0]), self.px(self.size[1]))
        self.area.center = (width // 2, height // 2)
        surface.set_clip(None)
        surface.fill((0, 0, 0))
        surface.set_clip(self.area)

    # Units to pixels and back

    def px(self, length):
        return round(length * self.scale)

    def at(self, point):
        return (self.area.x + point[0] * self.scale, self.area.y + point[1] * self.scale)

    def table_point(self, pixel):
        """Where on the table a pixel is, for the mouse."""
        return (
            (pixel[0] - self.area.x) / self.scale,
            (pixel[1] - self.area.y) / self.scale,
        )

    def box(self, rect):
        x, y, width, height = rect
        return pygame.Rect(self.at((x, y)), (self.px(width), self.px(height)))

    def _stroke(self, width):
        return max(1, self.px(width)) if width else 0

    # Images

    def blit(self, image, spot, special_flags=0):
        """Put an image's top left corner at spot."""
        self.surface.blit(image, self.at((spot[0], spot[1])), special_flags=special_flags)

    def place(self, image, special_flags=0, **anchor):
        """Put an image by any Rect keyword, such as center=(x, y)."""
        ((name, point),) = anchor.items()
        rect = image.get_rect(**{name: self.at(point)})
        self.surface.blit(image, rect, special_flags=special_flags)

    def clip(self, rect=None):
        self.surface.set_clip(self.area if rect is None else self.box(rect).clip(self.area))

    # Shapes

    def panel(self, rect, radius, top, bottom, border=None, alpha=255):
        rect = pygame.Rect(rect)
        box = self.box(rect)
        image = ui.panel(box.size, self.px(radius), top, bottom, border, alpha, self._stroke(2))
        self.surface.blit(image, box)

    def shadow(self, rect, radius, alpha=110, blur=10):
        """A soft shadow around rect, which is where the shadow falls."""
        x, y, width, height = rect
        size, soft = (self.px(width), self.px(height)), max(2, self.px(7))
        image = ui.shadow(size, self.px(radius), alpha, self.px(blur), soft)
        self.blit(image, (x - blur, y - blur))

    def circle(self, colour, centre, radius, width=0):
        pygame.draw.circle(
            self.surface, colour, self.at(centre), radius * self.scale, self._stroke(width)
        )

    def line(self, colour, start, end, width=1):
        pygame.draw.line(self.surface, colour, self.at(start), self.at(end), self._stroke(width))

    def lines(self, colour, closed, points, width=1):
        points = [self.at(point) for point in points]
        pygame.draw.lines(self.surface, colour, closed, points, self._stroke(width))

    def polygon(self, colour, points):
        pygame.draw.polygon(self.surface, colour, [self.at(point) for point in points])

    def ellipse(self, colour, rect, width=0):
        pygame.draw.ellipse(self.surface, colour, self.box(rect), self._stroke(width))

    def suit(self, suit, centre, size, ink=None):
        cardart.suit_shape(self.surface, suit, self.at(centre), size * self.scale, ink)

    # Text

    def font(self, size, weight="SemiBold"):
        return assets.font(self.px(size), weight)

    def width_of(self, words, size, weight="SemiBold"):
        return self.font(size, weight).size(words)[0] / self.scale

    def text(self, words, size, colour=ui.WHITE, weight="SemiBold", shadow=False, **place):
        """Draw words. Returns the rect they cover, in units."""
        ((name, point),) = place.items()
        rect = ui.text(
            self.surface,
            words,
            self.px(size),
            colour,
            weight,
            shadow,
            self.px(2),
            **{name: self.at(point)},
        )
        x, y = self.table_point(rect.topleft)
        return pygame.Rect(x, y, rect.width / self.scale, rect.height / self.scale)
