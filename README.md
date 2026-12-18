# Blackjack

Blackjack in Python and pygame, on the desktop and [in the browser](https://deuvarney.github.io/Blackjack_Python/).

## Play

With [uv](https://docs.astral.sh/uv/) installed:

```sh
git clone https://github.com/deuvarney/Blackjack_Python.git
cd Blackjack_Python
uv run python src/main.py
```

uv fetches Python and the dependencies on the first run.

## Controls

Use the mouse, or the keyboard:

| Key | Action |
|---|---|
| 1, 2, 3 | Add a $5, $25 or $100 chip |
| Backspace | Clear the bet |
| Enter or Space | Deal, or start over when broke |
| H, S | Hit, stand |
| D, P, R | Double, split, surrender |
| Y, N | Take or decline insurance |
| C | Coach on or off |

While cards are moving, a click or key only hurries them along.

## Table rules

- Six decks, shuffled between rounds once three quarters have been dealt.
- Blackjack pays 3:2. Insurance pays 2:1.
- The dealer stands on all 17s, takes a face-down card and checks for blackjack before you act.
- Double on any two cards, including after a split.
- Split equal ranks, up to four hands. Split aces get one card each, and 21 after a split is not a blackjack.
- Surrender half your bet as your first decision.
- Bets run from $5 to $500. You start with $1,000, saved between sessions, and get a fresh $1,000 if you run out. Leaving mid-hand forfeits the bet.

The coach outlines the move [basic strategy](https://en.wikipedia.org/wiki/Blackjack#Basic_strategy) recommends for these rules and notes when you do something else.

## Develop

```sh
uv run pytest                    # tests, no window needed
uv run ruff check .              # lint
uv run ruff format .             # format

# build the web version and run it in a headless browser
uv run --group web playwright install chromium
uv run --group web pytest -m web
```

Developer mode deals a chosen situation and saves nothing:

```sh
uv run python src/main.py --seed 7
uv run python src/main.py --cards 8,6,8,10     # player, dealer, player, dealer, then hits
```

On the web, add the same to the address: `?seed=7&cards=8,6,8,10`.

## Deploy

Run the **pages** workflow from the repository's Actions tab. It runs the tests, builds with pygbag and publishes to the `gh-pages` branch.

## Credits

Sounds are from [Casino Audio](https://opengameart.org/content/54-casino-sound-effects-cards-dice-chips) by [Kenney](https://kenney.nl), public domain (CC0). Cards are drawn by the game.
