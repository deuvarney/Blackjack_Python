"""Loading, relative to the code."""

from pathlib import Path

import pygame

ASSETS = Path(__file__).resolve().parents[1] / "assets"


class _Silence:
    def play(self):
        pass


def sound(name, volume):
    """A sound effect, or a silent stand-in if there is no audio device."""
    try:
        effect = pygame.mixer.Sound(ASSETS / "sounds" / f"{name}.ogg")
    except pygame.error:
        return _Silence()
    effect.set_volume(volume)
    return effect
