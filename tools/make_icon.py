"""Draw the browser tab's icon, web/icon.png, and the home-screen icon, web/apple-touch-icon.png.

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
