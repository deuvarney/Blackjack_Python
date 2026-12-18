"""Loading, relative to the code."""

import functools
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


@functools.cache
def font(size, weight="SemiBold"):
    """Poppins, bundled: the browser has no system fonts to rely on."""
    pygame.register_quit(font.cache_clear)  # A font does not outlive pygame.quit().
    return pygame.font.Font(ASSETS / "fonts" / f"Poppins-{weight}.ttf", size)
