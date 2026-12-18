"""Loading, relative to the code. Call these after the display mode is set."""

from pathlib import Path

import pygame

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def image(name):
    return pygame.image.load(ASSETS / name).convert()


def sound(name, volume):
    effect = pygame.mixer.Sound(ASSETS / name)
    effect.set_volume(volume)
    return effect
