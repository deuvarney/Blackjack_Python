"""Draw the browser tab's icon, web/icon.png, the home-screen icon, web/apple-touch-icon.png, and the app icons the web manifest names.

uv run python tools/make_icon.py
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from blackjack import cardart  # noqa: E402

if __name__ == "__main__":
    big = pygame.Surface((256, 256), pygame.SRCALPHA)
    pygame.draw.rect(big, (30, 14, 62), big.get_rect(), 0, 56)
    pygame.draw.rect(big, (60, 224, 255), big.get_rect().inflate(-12, -12), 10, 50)
    cardart.suit_shape(big, "S", (128, 130), 170, (255, 110, 214))
    pygame.image.save(pygame.transform.smoothscale(big, (64, 64)), ROOT / "web" / "icon.png")

    # iOS rounds the corners itself and shows transparency as black, so this one is a full square.
    touch = pygame.Surface((256, 256))
    touch.fill((30, 14, 62))
    pygame.draw.rect(touch, (60, 224, 255), touch.get_rect().inflate(-28, -28), 10, 40)
    cardart.suit_shape(touch, "S", (128, 130), 150, (255, 110, 214))
    pygame.image.save(
        pygame.transform.smoothscale(touch, (180, 180)), ROOT / "web" / "apple-touch-icon.png"
    )

    # App icons, drawn four times larger so their edges stay smooth. The maskable one is cut to a
    # circle or a squircle by the phone, so it is full bleed and its art stays inside the
    # central 80%.
    k = 4
    for size, name in ((192, "icon-192.png"), (512, "icon-512.png")):
        rounded = pygame.Surface((256 * k, 256 * k), pygame.SRCALPHA)
        pygame.draw.rect(rounded, (30, 14, 62), rounded.get_rect(), 0, 56 * k)
        frame = rounded.get_rect().inflate(-14 * k, -14 * k)
        pygame.draw.rect(rounded, (60, 224, 255), frame, 10 * k, 50 * k)
        cardart.suit_shape(rounded, "S", (128 * k, 130 * k), 170 * k, (255, 110, 214))
        pygame.image.save(pygame.transform.smoothscale(rounded, (size, size)), ROOT / "web" / name)
    safe = pygame.Surface((256 * k, 256 * k))
    safe.fill((30, 14, 62))
    pygame.draw.rect(safe, (60, 224, 255), safe.get_rect().inflate(-70 * k, -70 * k), 8 * k, 34 * k)
    cardart.suit_shape(safe, "S", (128 * k, 130 * k), 120 * k, (255, 110, 214))
    pygame.image.save(
        pygame.transform.smoothscale(safe, (512, 512)), ROOT / "web" / "icon-maskable-512.png"
    )
