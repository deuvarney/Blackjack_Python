# Blackjack

Blackjack in Python and pygame, on the desktop and [in the browser](https://deuvarney.github.io/Blackjack_Python/).

![The table in the default neon theme: the dealer at the top, two computer players, the player's hand of queen and ten against the dealer's ten, and buttons for hit, stand, double, split and surrender](docs/table.png)

## Play

With [uv](https://docs.astral.sh/uv/) installed:

```sh
git clone https://github.com/deuvarney/Blackjack_Python.git
cd Blackjack_Python
uv run python src/main.py
```

uv fetches Python and the dependencies on the first run.

### Install and play offline

The web version can be installed as an app (the install icon in the address bar in Chrome and Edge, **Add to Home Screen** on a phone) and plays with no connection after one visit. It needs a connection the first time, to fetch the game and the Python runtime it runs on, and on https only: the service worker that keeps them won't start on plain http. When a new version is published the game offers it in a small notice and waits for you to accept, because reloading would end a hand in play. Your bankroll and record are stored in the browser and don't need a connection.

## Controls

Choose **Simple** or **Betting** at the top of the window:

- **Simple:** hit or stand and try to beat the dealer. No money; wins, losses and pushes are counted and kept between sessions.
- **Betting:** the full game, with chips and a saved bankroll.

Use the mouse, or the keyboard:

| Key | Action |
|---|---|
| 1, 2, 3 | Add a $5, $25 or $100 chip |
| Shift + 1, 2, 3 | Take that chip off the bet (also Shift + click on a chip) |
| Backspace | Clear the bet |
| Enter or Space | Deal, or start over when broke |
| H, S | Hit, stand |
| D, P, R | Double, split, surrender |
| Y, N | Take or decline insurance |
| C | Coach on or off |
| ? or F1 | How to play |
| M | Switch between simple play and betting |
| T | Statistics |
| Esc | Settings |
| F or F11 | Fullscreen on or off (desktop) |

While cards are moving, a click or key only hurries them along.

The mode can only be changed between hands.

The desktop window can be resized or made fullscreen, and the web version follows the size of the page. The table is drawn at the screen's own resolution, so cards, text and the table stay sharp. The faces are pictures of a fixed size and soften on very large screens.

## Settings

The gear at the top right opens them. They are saved between sessions.

- **Computer players:** none to four (two to begin with). They take effect from the next deal.
- **Card speed:** slow, normal or fast.
- **Theme:** Neon (to begin with), Classic, Royale or Aurora.
- **Motion:** full or reduced. Reduced puts cards down almost at once, turns off the light show, dust and confetti and the pulsing of lights, and keeps faces from fidgeting (they still react to the hand). In the browser it starts reduced if your system asks for less motion, until you choose.
- **Stakes** (flag `high_stakes`, on): four tables, Low ($5-$500), Mid ($25-$2,500), High ($100-$10,000) and Private ($500-$50,000). The first is always open; each next one opens once your bankroll has reached $5,000, $25,000 and $100,000, and stays open after. Change tables between hands in Settings. If a loss leaves you short of a table's minimum bet, you drop to the highest one you can cover. Resetting the bankroll goes back to Low.
- **Light show:** the bulbs round the rail, lamps over the felt, drifting dust and confetti on a win. On or off.
- **Sound** and **Coach:** on or off.
- **Statistics:** opens your record (see below).
- **Bankroll:** reset to $1,000, between hands. It asks a second time.

Computer players hold their cards in a fan. Totals are marked **hard** (orange) or **soft** (blue: an ace is counting 11).

Computer players follow basic strategy by their total: they hit, stand, double and surrender, but never split or take insurance. Their results don't affect your money.

## Statistics

Each mode keeps its own record, saved between sessions. In betting mode it is saved with your bankroll: hands played, won, lost and pushed, win rate, blackjacks, your biggest win, your net result, and a chart of the bankroll after each of the last 200 hands. Press **T**, or use **Statistics** in the settings. Resetting the bankroll keeps the record and shows as a jump on the chart. Simple mode's record has the counts without the money or the chart. **Clear record** on the statistics screen, pressed twice, starts the current mode's record again; it does not touch your bankroll.

## Feature flags

Newer features can be switched on and off in the game: **Settings > Features**. The choice is saved with your game. They can also be named from the command line, the page address or the environment, which wins over the saved choice (and the Features screen says so):

```sh
uv run python src/main.py --flags high_stakes
BLACKJACK_FLAGS=high_stakes uv run python src/main.py
```

On the web, add `?flags=high_stakes` to the address. Put a `-` before a name to switch off one that is on by default: `?flags=-portraits_v2`. The flags are listed in [src/blackjack/flags.py](src/blackjack/flags.py):

| Flag | Default | What it does | Issue |
|---|---|---|---|
| `adaptive_quality` | off | Lower the drawing quality while frames are running slow | #51 |
| `high_stakes` | on | Tables with higher limits that unlock as the bankroll grows | #27 |
| `wide_layout` | on | A shorter table with bigger controls for phones held sideways and other wide screens | #91 |
| `rule_options` | on | Choose the number of decks, whether the dealer hits soft 17 and whether you may surrender | #93 |
| `counting_practice` | on | Show the Hi-Lo running count, or keep it yourself and check it (Settings > Rules > Card counting) | #94 |
| `daily_challenge` | on | Twenty hands from $1,000 on a shoe shuffled the same for everyone that day (Settings > Daily) | #95 |
| `accessibility` | on | Arrow keys and Enter in the menus, and the table described in words for screen readers | #97 |
| `how_to_play` | on | A ? button next to the settings that explains the game and its keys | #92 |
| `portraits_v2` | on | New, more mature portraits whose heads always lean out of their frames | #40 |

## Table rules

These are the betting rules. Simple play uses the same shoe and dealer, with hit and stand only.

- Six decks (1, 2, 4 or 8 in **Settings > Rules**), shuffled between rounds once three quarters have been dealt.
- Blackjack pays 3:2. Insurance pays 2:1.
- The dealer stands on all 17s (or hits soft 17, in Settings > Rules), takes a face-down card and checks for blackjack before you act.
- Double on any two cards, including after a split.
- Split equal ranks, up to four hands. Split aces get one card each, and 21 after a split is not a blackjack.
- Surrender half your bet as your first decision (it can be turned off in Rules).
- Bets run from $5 to $500. You start with $1,000, saved between sessions, and get a fresh $1,000 if you run out. Leaving mid-hand forfeits the bet.

The coach outlines the move [basic strategy](https://en.wikipedia.org/wiki/Blackjack#Basic_strategy) recommends for these rules and notes when you do something else.

## How it works

```mermaid
flowchart LR
    main["main.py<br/>desktop and browser"] --> game["game<br/>input, main loop"]
    game --> table["table<br/>bankroll, bet, shoe, settings"]
    table --> round["round<br/>one hand as a state machine"]
    round --> rules["rules, cards, hand"]
    bots["bots"] --> strategy["strategy<br/>basic strategy chart"]
    game --> bots
    table -. saves through .-> storage["storage<br/>file or browser"]
    game --> view["view<br/>layout and buttons"]
    view --> look["scene, ui, lights,<br/>cardart, avatars"]
    look --> canvas["canvas<br/>1024x768 to the screen"]
    subgraph nopygame ["no pygame in here: tested without a window"]
        table
        round
        rules
        bots
        strategy
    end
```

The rules are plain Python. `Round.actions()` says what is allowed, and the interface shows exactly that. The drawing code reads the state and never changes it. Cards, chips and the table are drawn in code; only the portraits are pictures.

### Why it is built this way

- **pygame-ce and pygbag.** One code base runs on the desktop and in the browser. The browser runs Python 3.12, so that is the minimum version, and audio is OGG.
- **Rules without pygame.** The tests deal chosen cards and check every rule without a window; the whole suite runs in a few seconds. A type checker covers the same modules.
- **Money in whole cents, bets in multiples of $5.** Blackjack pays 3:2 and surrender returns half, so these never need a fraction.
- **One layout, scaled.** The table is measured on 1024x768 and drawn at the screen's own resolution, so it stays sharp in a window, fullscreen or a page of any size.
- **A saved game that survives damage.** A save file that is missing, corrupt or edited is ignored, never fatal; bad values fall back to the defaults.
- **Deploys are manual.** The *pages* workflow tests first and then publishes, so a deploy is always a decision.

## Develop

```sh
uv run pytest                    # tests, no window needed
uv run ruff check .              # lint
uv run ruff format .             # format
uv run mypy                      # types, for the rules and their helpers
uv run pytest --cov=blackjack    # tests with coverage

# build the web version and run it in a headless browser
uv run --group web playwright install chromium
uv run --group web pytest -m web
```

Developer mode deals a chosen situation and saves nothing:

```sh
uv run python src/main.py --seed 7
uv run python src/main.py --cards 8,6,8,10     # player, dealer, player, dealer, then hits
```

In developer mode the line under the title also shows the frame rate and average frame time, so a slow computer or browser can be checked while the game runs.

On the web, add the same to the address: `?seed=7&cards=8,6,8,10`.

## Deploy

Run the **pages** workflow from the repository's Actions tab. It runs the tests, builds with [tools/build_web.py](tools/build_web.py) and publishes to the `gh-pages` branch.

The loading screen is [web/page.tmpl](web/page.tmpl), adapted from [pygbag](https://github.com/pygame-web/pygbag)'s default page (MIT).

The page's icons and link preview picture are made by `tools/make_icon.py` and `tools/make_preview.py`. Run them again if the look changes.

## Licence

The code is under the [MIT licence](LICENSE). The sounds and the font keep their own licences, below.

## Credits

Sounds are from [Casino Audio](https://opengameart.org/content/54-casino-sound-effects-cards-dice-chips) by [Kenney](https://kenney.nl), public domain (CC0). The font is [Poppins](https://github.com/itfoundry/Poppins), under the [SIL Open Font License](src/assets/fonts/OFL.txt). Cards, table and lights are drawn by the game. The dealer's and players' heads and shoulders are sculpted and lit by [tools/render_avatars.py](tools/render_avatars.py), and the game draws their eyes, brows and mouths as they move. The tool needs running only when the sculptures change:

```sh
uv run --group art python tools/render_avatars.py
```
