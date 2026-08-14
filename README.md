# Stellar Salvage

A two-player hex-grid salvage game built with Python and Pygame. Race a
rival AI ship across a shrinking hex map, banking wreck and crystal
salvage as you go. Every sector you leave collapses behind you — so
mobility is as valuable as the salvage itself.

## Rules

- You and the rival ship take turns moving to an open, adjacent hex sector.
- The sector you *leave* collapses immediately — gone for both ships, for
  the rest of the run.
- Landing on a wreck or crystal banks its value automatically.
- You can't move onto a collapsed sector, or onto the sector your
  opponent currently occupies.
- If it's your turn and you have no open sector to move to, you're
  stranded: you sit out while the other ship keeps taking its turns
  alone, still collecting whatever it can still reach. The run only
  truly ends once **both** ships are stranded at the same time.
- Whoever has the higher banked total when the run ends wins.

## Running it

```bash
pip install pygame
python3 main.py
```

## Controls

- Click a highlighted sector to move there.
- **Easy** / **Hard** buttons pick the rival's difficulty (starts a new game).
- **New Game** resets the board.

## Rival AI

- **Easy** — one-ply greedy: scores each candidate move by the salvage it
  would collect plus a small mobility bonus, with a touch of randomness.
- **Hard** — real minimax search with alpha-beta pruning, several plies
  deep. It understands turn-skipping (a stranded side sits out rather
  than ending the game), so it can reason about trapping you early to
  grab a run of free solo turns.

## Project structure

```
game_logic.py   # pure game rules, hex grid math, AI — no pygame dependency
ui.py           # pygame rendering, input handling, main loop
main.py         # entry point: python3 main.py
```

`game_logic.py` has no UI dependency at all, so the rules and AI can be
tested or reused independently of how the board is drawn.