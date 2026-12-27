"""Developer mode: a seed or stacked cards, from the command line or the page address.

    python src/main.py --seed 7 --cards A,8,K,8
    https://.../?seed=7&cards=A,8,K,8

Feature flags go the same way (--flags, ?flags=), see flags.py.

Cards are listed in deal order: player, dealer, player, dealer, then hits. Nothing is saved.
"""

import argparse
from typing import NamedTuple
from urllib.parse import parse_qs

from .cards import Card


class Options(NamedTuple):
    seed: int | None = None
    cards: tuple = ()
    flags: str = ""  # Feature flags, as given: see flags.py. They do not turn developer mode on.

    @property
    def on(self):
        return self.seed is not None or bool(self.cards)


def card_list(text):
    return tuple(Card.parse(part) for part in text.split(",") if part.strip())


def from_args(argv):
    parser = argparse.ArgumentParser(description="Blackjack")
    parser.add_argument("--seed", type=int, help="shuffle the same way every time")
    parser.add_argument("--cards", type=card_list, default=(), help="deal these first: A,8,K,8")
    parser.add_argument("--flags", default="", help="feature flags: high_stakes,-portraits_v2")
    args = parser.parse_args(argv)
    return Options(args.seed, args.cards, args.flags)


def from_query(query):
    """Read "?seed=7&cards=A,8". A value that makes no sense is ignored."""
    values = parse_qs(query.removeprefix("?"))
    seed, stacked = None, ()
    try:
        seed = int(values["seed"][0])
    except (KeyError, ValueError):
        pass
    try:
        stacked = card_list(values["cards"][0])
    except (KeyError, ValueError):
        pass
    return Options(seed, stacked, values.get("flags", [""])[0])
