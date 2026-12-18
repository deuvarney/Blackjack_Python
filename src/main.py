"""Entry point, for the desktop and for pygbag in the browser."""

import asyncio
import sys
import traceback

import pygame  # noqa: F401  (pygbag reads this to decide what to load)

from blackjack.game import Game


async def main():
    if sys.platform != "emscripten":
        await Game().run()
        return
    import platform

    platform.window.console.log("game: started")
    try:
        await Game().run()
    except Exception:
        platform.window.console.error(traceback.format_exc())
        raise


if __name__ == "__main__":
    asyncio.run(main())
