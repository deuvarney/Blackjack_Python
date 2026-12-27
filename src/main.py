"""Entry point, for the desktop and for pygbag in the browser."""

import asyncio
import os
import random
import sys
import traceback

import pygame  # (pygbag reads this to decide what to load)

from blackjack import devmode
from blackjack.flags import Flags
from blackjack.game import Game
from blackjack.storage import MemoryStore


def create_game(options):
    text = ",".join(part for part in (os.environ.get("BLACKJACK_FLAGS"), options.flags) if part)
    flags = Flags.parse(text)  # The address or command line comes last, so it wins.
    if flags.unknown:
        print(f"unknown feature flags: {', '.join(flags.unknown)}", file=sys.stderr)
    if not options.on:
        return Game(flags=flags)
    store = MemoryStore()
    if options.cards:
        store.save({"bots": 0})  # So the cards go where the deal order says.
    return Game(store, random.Random(options.seed), options.cards, dev=True, flags=flags)


async def main():
    if sys.platform != "emscripten":
        await create_game(devmode.from_args(sys.argv[1:])).run()
        return
    import platform

    platform.window.console.log("game: started")
    platform.window.console.log(f"game: pygame-ce {pygame.version.ver}")
    # The page's loading screen stays up until there is a table to show.
    splash = platform.window.document.getElementById("splash")
    try:
        query = str(platform.window.location.search)
        game = create_game(devmode.from_query(query))
        game.update()
        await asyncio.sleep(0)
        if splash:
            splash.style.display = "none"
        await game.run()
    except Exception:
        platform.window.console.error(traceback.format_exc())
        if splash:
            splash.querySelector("h1").innerText = "Something went wrong. Please reload."
        raise


if __name__ == "__main__":
    asyncio.run(main())
