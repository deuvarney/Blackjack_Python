# Roadmap

## Built

| Area | Change | Issues |
|---|---|---|
| Project | uv, pygame-ce, Python 3.12, tests, CI, Ruff, Dependabot | #2, #4, #5, #7 |
| Project | Rules separate from pygame; web smoke test and deploy workflow | #6, #8, #9 |
| Fixes | Runs from any folder; dealer draws to 17; naturals win; left click only; long hands fit; frame cap | #3, #10–#14 |
| Assets | Cards drawn in code; CC0 sounds | #15 |
| Rules | Face-down dealer card and peek; chips and saved bankroll; split, insurance, surrender; six-deck shoe | #16, #17, #21–#23, #25 |
| Play | Soft and hard totals, reasons for results, keyboard, coach, animations, developer mode | #18–#20, #24, #26 |
| Play | Larger 2.5D table, perspective card turns, new buttons and type; simple and betting modes | #36 |
| Play | Up to four computer players with animated faces; settings menu; Shift takes chips off; slower card turns | #37 |
| Look | Lit 3D-style portraits and a dealer at the table; fanned hands; colour-coded totals; four themes with a light show | #38, #39 |
| Look | Faces that move smoothly: layered portraits with eyes, brows and mouth drawn live | #38 |
| Fixes | Long hands stay clear of other players; no replayed confetti | #43, #44 |
| Project | Web page with a loading screen, its own icon and no click to start | #45 |
| Look | Drawn at the screen's resolution; resizable window and fullscreen | #47 |
| Project | One required check with a skip label for browser tests; types and coverage; MIT licence; page description, link preview and icons; README picture and diagram; protected master | #53–#58 |
| Fixes | A hand's total shows as soon as its own cards land | #52 |
| Look | The shoe is shown being reshuffled | #50 |
| Play | Statistics screen: record and bankroll chart (T) | #67 |
| Project | Installable and playable offline in the browser | #68 |
| Fixes | A browser that refuses to save no longer stops the game; it says so | #76 |
| Project | Feature flags (`--flags`, `?flags=`); the browser and desktop run the same pygame-ce | #77, #79 |
| Play | Clear the record; a record for simple mode; reduced motion | #81, #83 |
| Play | Adaptive quality: lights and faces ease off when frames come late (`adaptive_quality`, off) | #51, #84 |
| Play | Higher-stakes tables that unlock as the bankroll grows (`high_stakes`, off) | #27, #85 |
| Look | More mature portraits whose heads always lean out (`portraits_v2`, on) | #40, #86 |

## Planned

| Change | Size | Issue |
|---|---|---|
| Sharper portraits for large screens | Small | #40 |
| Add other card games ([notes](other-games-and-3d.md)) | Large | #41 |
| Decide whether to move to an engine with real 3D ([notes](other-games-and-3d.md): stay for now) | Medium | #35 |
| Monitor and improve performance | Medium | #48 |

## Ideas, not yet filed

- Card counting practice.
- Daily challenges from a seeded shoe.
