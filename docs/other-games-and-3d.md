# Other card games (#41) and real 3D (#35)

Nothing here is built, and there is no feature flag for either: a flag marks code that exists. This
note says what each would cost and what I would do first, so the decision can be made with the facts
in one place. Engine figures (download size, browser support) were not measured and need checking
before anyone relies on them.

## What the code already separates

Blackjack is split along the lines another game would need:

| Shared by any card game | Blackjack only |
|---|---|
| `cards.py` (card, shoe), `animation.py` (card movement) | `rules.py`, `hand.py`, `round.py`, `strategy.py`, `bots.py` |
| `cardart.py`, `scene.py`, `ui.py`, `lights.py`, `themes.py` | `view.py` layout of seats, bets, hands and buttons |
| `storage.py`, `flags.py`, `quality.py`, `avatars.py` | `table.py` mixes the shared bankroll with blackjack's bet and round |
| `canvas.py` (1024x768 table, scaled) | `game.py` mixes the main loop with blackjack's input |

So the drawing kit is reusable. The state is not: `Table` and `Game` assume one round type, and
`View` is one large class for blackjack's screen.

## #41: other card games

Order I would take them in, easiest first:

1. **War.** No decisions beyond "go to war". It would prove the split without new art.
2. **Baccarat.** One bet, then fixed drawing rules: the rules module is small and testable, and it
   uses the shoe and the chips as they are.
3. **Video poker.** One player and a pay table; needs a hold-cards control and a pay-table display.
4. **Solitaire** needs dragging, which the mouse and touch code does not have yet.
5. **Poker against computer players** is the large one: betting rounds, hand ranking and opponents.

Before the first of them:

- **A screen for choosing the game**, and a way back to it.
- **A `Game` interface** that `Table`/`Round`/`View` for blackjack plug into: what to draw, what a
  click or key does, and what is saved. Do this by extracting from blackjack, with its tests green
  after every step, not by designing it in the abstract.
- **A decision on the bankroll.** I would share it: one balance and one statistics record per game
  (the `Stats` class already stands alone), and the stakes tables of #27 apply to all.
- **A name.** "Blackjack" is the title, the repository, the page address and the installed app's
  name. Renaming moves the Pages address, which the link preview and the service worker use.

Each game then gets its own flag and its own issue, as the issue asks.

## #35: real 3D

The look the game has is pre-rendered art with a live face, and that is worth keeping in mind when
weighing the alternatives: they trade a working, tested, small build for things the current look
cannot do (head turns, hands, a dealer who deals, a moving camera).

| Option | Keeps the Python rules and tests? | Cost |
|---|---|---|
| Stay on pygame-ce, more pre-rendered art | Yes | Cheapest. Sharper and more varied portraits, maybe a few more head angles. Hands and camera moves stay out of reach. |
| Panda3D or Ursina | Yes | Needs a check that a browser build exists and is usable; pygbag is how this one reaches the browser today. |
| Godot | No: GDScript, so rules, strategy, bots and statistics are ported and their tests written again | The best tooling for characters and a web export; the largest rewrite. |
| Three.js or Babylon.js | No: TypeScript | Web first and light; the desktop version would need a wrapper such as Electron or Tauri. |

What would settle it is a spike, not a document: one afternoon with each of the two serious
candidates showing a lit head that turns and a card flipping in the browser, measured for download
size, first-frame time and frame rate on a phone, which is the weakest device that matters.

My recommendation: **stay on pygame-ce for now.** The first portraits and the new ones show how far
pre-rendering goes, #51 keeps frame times in check on weak devices, and a rewrite would stop all
other work. Revisit when there is a concrete thing only 3D can do, such as a dealer who deals, and
then run the spike. If other games (#41) are added first, build them on the split above: a Godot port
would be easier from a codebase whose rules are already separate from its drawing.
