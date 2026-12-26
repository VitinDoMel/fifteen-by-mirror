# fifteen-by-mirror

[![make.fun · u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/VitinDoMel/fifteen-by-mirror/rank.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/VitinDoMel/fifteen-by-mirror/reward.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)

Fewest moves for 4 by 4 sliding puzzles, exact, in Python 3.13 with the standard library only.

- `main.py` reads the one `.in` file of `MAKEFUN_INPUT_DIR` (or `/input`) and writes the `.out` file to `MAKEFUN_OUTPUT_DIR` (or `/output`).
- `tables.txt` holds three pattern tables of five tiles, as one line of text.
- `tools/make_tables.py` works the tables out from scratch (about half a minute) and says how they are laid out.

## How it proves its answers

The bound is the sum of exact distances of three groups of tiles that share none, `1 2 3 6 7`, `5 9 10 13 14` and `4 8 11 12 15`, each told apart by where the blank is. It is read twice, on the board and on its mirror image, and the larger reading counts. Neither reading can be more than the true number of moves, and each move changes a reading by exactly one, so one parity per pattern is enough to follow both.

The search is A* in layers two moves apart, and goes two moves at a time. A layer is finished before the next one starts, so when the solved board is met, every shorter length has been searched to its end. Nothing is guessed, cut short or fitted to a board.

MIT license.
