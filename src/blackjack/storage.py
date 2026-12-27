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

    problem = None  # What stopped the last save, or None. Every store has one.

    def __init__(self):
        self.data = {}

    def load(self):
        return dict(self.data)

    def save(self, data):
        self.data = dict(data)


class FileStore:
    problem = None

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
            self.problem = None
        except OSError as error:
            self.problem = str(error)
            print(f"could not save: {error}", file=sys.stderr)


class BrowserStore:
    """The page's localStorage. It can refuse: when it is full, or when the browser keeps it
    switched off, as some private windows do. The game then goes on without saving."""

    problem = None

    def load(self):
        import platform

        try:
            return _decode(platform.window.localStorage.getItem(KEY))
        except Exception as error:  # A JavaScript error arrives as a plain Exception.
            self.problem = str(error)
            return {}

    def save(self, data):
        import platform

        try:
            platform.window.localStorage.setItem(KEY, json.dumps(data))
            self.problem = None
        except Exception as error:
            self.problem = str(error)
            print(f"could not save: {error}", file=sys.stderr)


def default_store():
    if sys.platform == "emscripten":
        return BrowserStore()
    import pygame

    return FileStore(Path(pygame.system.get_pref_path("deuvarney", "blackjack")) / f"{KEY}.json")
