# Blackjack

pygame-ce blackjack that runs on the desktop and, through pygbag, in the browser.

## Commands

```sh
uv run python src/main.py [--seed N] [--cards A,8,K,8]
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run --group web pytest -m web       # needs network and `playwright install chromium`
```

## Layout

```
src/main.py          entry point (desktop and web)
src/blackjack/
  rules.py           table options
  cards.py hand.py   card, shoe, hand
  round.py           one round as a state machine
  table.py           bankroll, bet and shoe across rounds
  strategy.py        basic strategy chart and advice
  storage.py         save file or browser storage
  devmode.py         --seed and --cards
  animation.py       card movement over time
  view.py cardart.py layout and drawing
  game.py            input and main loop
src/assets/          sounds and their licence
tests/               tests/web/ holds the browser smoke test
docs/ROADMAP.md
```

## Things to know

- `rules.py`, `cards.py`, `hand.py`, `round.py`, `table.py`, `strategy.py`, `animation.py` and `devmode.py` must not import pygame.
- `Round.actions()` is the only source of what is allowed. `act()` ignores anything else, and the interface shows exactly those actions.
- Money is whole cents. Bets are multiples of $5 so 3:2 and halves stay exact.
- Stacked cards are listed in deal order: player, dealer up, player, dealer hole, then hits.
- pygbag bundles everything under `src/`, so tests and tools stay outside it.
- The browser runs Python 3.12: no newer syntax. Audio must be OGG.
- A Python error in the browser leaves the last frame on screen. `src/main.py` sends the traceback to the console, which the smoke test reads.
- The smoke test clicks the Deal button by position. Update it if the button moves.
- Changing a table rule means checking `FELT` in `rules.py`, the chart in `strategy.py` and the README.

## Conventions

- One GitHub issue per change; a pull request closes its issues.
- Every bug fix comes with a test that failed before it.
- Deployment is manual: the `pages` workflow.
