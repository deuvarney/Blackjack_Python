"""Entry point, for the desktop and for pygbag in the browser."""

import asyncio
import random
import sys
import traceback

import pygame  # (pygbag reads this to decide what to load)

from blackjack import devmode
from blackjack.game import Game
from blackjack.storage import MemoryStore


def create_game(options):
    if not options.on:
        return Game()
    store = MemoryStore()
    if options.cards:
        store.save({"bots": 0})  # So the cards go where the deal order says.
    return Game(store, random.Random(options.seed), options.cards, dev=True)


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
