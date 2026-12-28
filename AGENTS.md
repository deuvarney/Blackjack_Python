# Blackjack

pygame-ce blackjack that runs on the desktop and, through pygbag, in the browser.

## Commands

```sh
uv run python src/main.py [--seed N] [--cards A,8,K,8]
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run mypy                            # the modules that must not import pygame
uv run pytest --cov=blackjack          # CI requires 95% (it was 97% when set)
uv run python tools/build_web.py       # web build into src/build/web
uv run python tools/benchmark.py       # frame times, before and after a speed change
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
  stats.py           the player's record, saved with the bankroll
  strategy.py        basic strategy chart and advice
  bots.py            how computer players play
  themes.py          the colours of each theme
  storage.py         save file or browser storage
  devmode.py         --seed, --cards and --flags
  flags.py           feature flags and their defaults
  animation.py       card movement over time
  view.py            layout and controls
  canvas.py          table coordinates to screen pixels
  scene.py ui.py     room, table, shoe, shadows, chips, text
  lights.py          bulbs, lamps, dust and confetti
  cardart.py         card faces, backs and the 3D turn
  avatars.py         dealer's and players' portraits and moods
  game.py            input and main loop
src/assets/          sounds and font with their licences, rendered portraits
tools/               benchmark.py, build_web.py, make_icon.py, make_preview.py (`--group web`), render_avatars.py (`--group art`)
web/                 the page pygbag fills in (loading screen), the icons and the link preview picture
tests/               tests/web/ holds the browser smoke test
docs/ROADMAP.md
```

## Things to know

- `rules.py`, `cards.py`, `hand.py`, `round.py`, `table.py`, `stats.py`, `strategy.py`, `bots.py`, `counting.py`, `daily.py`, `animation.py`, `themes.py`, `flags.py` and `devmode.py` must not import pygame.
- `Round.actions()` is the only source of what is allowed. `act()` ignores anything else, and the interface shows exactly those actions.
- The layout is measured on a 1024x768 table (`layout.STANDARD`); `canvas.py` scales it to the screen. Windows at least 1.7 times wider than tall (a phone sideways, a 16:9 window) get `layout.COMPACT`, 1024x570, with smaller cards and a two-column settings screen (flag `wide_layout`). `view.use_layout()` swaps the places in `view` and `scene` at run time and `Game.fit()` chooses by shape, so read places such as `DEALER_Y`, `BAR_Y`, `SEAT_SPOTS`, `CARD_SIZE`, `scene.RAIL` when drawing, never copy them at import, and put a new place in `Layout` for both shapes. A test checks that every button is on the table and none overlap in both; look at a compact render too (`tests/test_game.py` has the pattern: set `game.window.size`). Draw through the `Canvas`, never straight on the screen, and make images at `canvas.px()` of their size so they stay sharp. Mouse positions go through `Game.table_point`.
- Cache anything that takes long to draw, keyed by scale, and bound the cache: resizing makes new scales. The browser is slower than the desktop, so it stops at `WEB_MAX_SCALE`.
- Simple mode is a `Round` with `simple=True`: no bet, hit and stand only.
- A new feature starts as a line in `FLAGS` (`flags.py`) and an `if flags["name"]` where it plugs in, and the README's table lists it (a test checks). Make it the default when it is done; delete the flag and the old way once it has been the default a while. Flags are never saved.
- `quality.py` (flag `adaptive_quality`) lowers the light show and the face rate when frames come late, and never raises quality it has had to take back. Anything new that is costly to draw should ask `View.lit` or `View.face_rate`, not the setting.
- Settings live on `Table`: their allowed values in `CHOICES`, a new player's in `DEFAULTS`. Tests set the default number of computer players to 0 so stacked cards land where expected.
- With computer players the deal goes round the seats from the right of the screen, so stacked cards are not in the plain order above. `--cards` in developer mode turns them off.
- A reshuffle is only drawn: `Table.deal()` shuffles at once and notes `shuffled_from`; the `Animator` holds the first card back while `shuffling()`, and the view counts the piles from that number.
- Show a card's value only after `Animator.settled()` says it has turned over. A label beside a hand waits for `at_rest()` of each of its cards, but not for other hands' cards; results wait until nothing is moving.
- Money is whole cents. Bets are multiples of $5 so 3:2 and halves stay exact.
- Stacked cards are listed in deal order: player, dealer up, player, dealer hole, then hits.
- pygbag bundles everything under `src/`, so tests and tools stay outside it.
- Build the web version with `tools/build_web.py`, not pygbag directly: it passes our page, icon and start-without-a-click option.
- Pictures the page names (`apple-touch-icon.png`, `preview.png`, the manifest's icons) must be listed in `EXTRAS` in `tools/build_web.py`, or they 404 on the live site. A test checks. Their addresses in `page.tmpl` are absolute, for link previews, so change them if the site moves.
- Offline play is `web/sw.js` (a template: `build_web.py` fills in `VERSION` and `SHELL_FILES`), `web/manifest.webmanifest` and the script in `page.tmpl`. The version hashes the sources, not pygbag's archive, which differs on every build. A file the page needs offline must be in `SHELL_FILES`; pygbag's runtime from `pygame-web.github.io` is kept as it loads, so change `RUNTIME_HOST` if pygbag moves its CDN. A new worker waits until the player accepts it, so a reload never ends a hand. Browser tests: offline start and the update path.
- `web/page.tmpl` is pygbag's default page with our loading screen. Compare it with the new default when upgrading pygbag. `src/main.py` hides `#splash` once the first frame is drawn.
- `mypy` is configured in `pyproject.toml` for the pygame-free modules only. Add a module to its `files` list when it joins them.
- `pygame-ce` is pinned to the version pygbag's CDN gives the browser (Dependabot ignores it). A browser test fails when they differ; then bump the pin to the new one.
- The browser runs Python 3.12: no newer syntax. Audio must be OGG.
- A Python error in the browser leaves the last frame on screen. `src/main.py` sends the traceback to the console, which the smoke test reads.
- The smoke test finds the Deal button through `view.buttons()` and recognises the table by the violet felt of the default theme.
- A theme is one entry in `themes.py`; the settings menu picks it up. The menu has room for four.
- Faces are the costliest thing drawn. They run on their own clock at `FACE_RATE` (30 a second, taking turns), and `avatars` keeps the latest picture of each person, so an unchanged pose is not drawn again: always give a face its pose through `Mood`, and never draw one from a changing value that is not in the pose. Measure a speed change with `tools/benchmark.py`; it reports CPU time, because wall time on a busy machine is far too noisy to compare.
- Lights and faces use their own random generators, so they never change the deal.
- Don't edit the portraits by hand: change `tools/render_avatars.py` and run it. It renders only the still layers: eyes, brows and mouth are drawn each frame by `avatars.py`, which holds the face colours (`FACES`) and expressions.
- The dealer, the biggest face, has a second sheet with layers 3 times its size in `src/assets/avatars/hires/` (`tools/render_avatars.py --hires`), which `avatars.layers` loads on the desktop only: the browser never draws that big and keeps the 2-times sheet. It cost about 0.3 ms a frame in `tools/benchmark.py`.
- Keep faces moving through the springs in `Mood`; setting a pose value directly makes it jump.
- A player's head is drawn over the frame, so it can come out of it (`pop`). With `portraits_v2` it rests at `OUT_AT_REST` and leans further when excited; without the flag it rests inside the circle (`pop` 0), and a test checks that geometry. The first portraits stay in `src/assets/avatars/classic/` for that: `tools/render_avatars.py --classic` makes them again, byte for byte. Change `PEOPLE`/`CLASSIC_PEOPLE` there, and `FACES`/`CLASSIC_FACES` in `avatars.py`, never the PNGs.
- Stakes (`STAKES` in `rules.py`, flag `high_stakes`) swap `Table.rules` for the table's limits and chips, so read limits and chips from `table.rules`, never `RULES`. A table opens at the bankroll's saved peak (`best`), and `Table._seat_at_stakes` is the one place that picks the table. Chip keys 1-3 are the table's three chips. Chip buttons use `chip_label` (`$2.5K`) to fit.
- Card counting (`counting.py`, flag `counting_practice`) is Hi-Lo over the cards that can be seen: `Animator.seen` (face up and finished turning) for the open round, and `Table.count_base` for the rounds put away by `Table._retire_round()`, which is the only place a round is dropped. The count starts again at a shuffle or a new shoe. The setting is `Table.count` (off, show, practice) and its row is on the Rules screen, open even in the middle of a hand; the player's own count and the score of their checks are saved.
- The daily challenge (`daily.py`, flag `daily_challenge`) puts the player's own table aside in `Daily.own` and sits at a fresh $1,000 table with standard rules, no computer players and a shoe seeded by the date (`Table.start_daily`, `leave_daily`). While it runs, `Table.save` writes the player's own values, stats and `best` are not touched, and settings that would change the table are refused. Only the first finished try of a day goes in `daily_scores`. Tests set `table.today`.
- Accessibility (flag `accessibility`): `speech.py` turns the table into words (only what the player can see, never the hole card) and `Game.narrate()` says it through `Game.announce()` into the page's `#live` region when the cards have stopped; on the desktop it is only kept in `Game.said`. With a menu open, the arrow keys, Tab and Enter move a focus ring over the enabled buttons (`Game.move_focus`). Results are never shown by colour alone: they come with words (`explain`, `Hand.total`). Sound has levels (`LEVELS` in `game.py`); old on/off saves convert.
- Changing a table rule means checking `dealer_line` in `rules.py` (the felt's wording, also in `scene.printed_rules`), the chart in `strategy.py` (`HITS_SOFT_17` holds its cells for a dealer who hits soft 17; `tests/test_strategy.py` checks them) and the README. The options (decks, soft 17, surrender) are `Table` settings under the `rule_options` flag; `Table.set_rules` turns them into `Table.rules` and the shoe, so read rules from `round_.rules`, not `RULES`.

## Conventions

- One GitHub issue per change; a pull request closes its issues.
- Every bug fix comes with a test that failed before it.
- Deployment is manual: the `pages` workflow. It runs the `test` workflow first.
- CI is one job, **Check**, and master requires it. Keep its name if you rename the job, or the requirement waits forever.
- The label `skip-e2e` skips the browser steps on a pull request. Only a person adds it. `e2e-not-run` marks the pull request until the browser tests have run and passed.
