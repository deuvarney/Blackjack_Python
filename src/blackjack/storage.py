"""Saving the bankroll between sessions. Damaged data is ignored, never fatal."""

import json
import os
import sys
from pathlib import Path

KEY = "blackjack.v1"


def _decode(text):
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


class MemoryStore:
    """Keeps nothing beyond this run. Used in developer mode."""

    def __init__(self):
        self.data = {}

    def load(self):
        return dict(self.data)

    def save(self, data):
        self.data = dict(data)


class FileStore:
    def __init__(self, path):
        self.path = Path(path)

    def load(self):
        try:
            return _decode(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError):
            return {}

    def save(self, data):
        temporary = self.path.with_suffix(".tmp")
        try:
            temporary.write_text(json.dumps(data), encoding="utf-8")
            os.replace(temporary, self.path)
        except OSError as error:
            print(f"could not save: {error}", file=sys.stderr)


class BrowserStore:
    def load(self):
        import platform

        return _decode(platform.window.localStorage.getItem(KEY))

    def save(self, data):
        import platform

        platform.window.localStorage.setItem(KEY, json.dumps(data))


def default_store():
    if sys.platform == "emscripten":
        return BrowserStore()
    import pygame

    return FileStore(Path(pygame.system.get_pref_path("deuvarney", "blackjack")) / f"{KEY}.json")
