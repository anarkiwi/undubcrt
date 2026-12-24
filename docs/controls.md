# Parameter ranges

While an app runs, holding a parameter's key steps it from 0 to its limit and round again.
An app sets the limits of parameters 0–7 when it starts. A parameter whose limit is 0
never moves: **Right Shift** does nothing in the remix tool.

Values each key steps through, from `python -m tools.probe controls`:

| App | Key | F1 | F3 | F5 | F7 | CRSR ↑↓ | CRSR ←→ | Left Shift | Right Shift |
|-----|-----|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | **1** | 4 | 2 | 8 | 8 | 33 | 5 | 5 | 16 |
| 1 | **2** | 8 | 16 | 16 | 16 | 16 | 8 | 8 | 4 |
| 2 | **3** | 16 | 8 | 32 | 64 | 64 | 8 | 8 | 4 |
| 3 | **4** | 32 | 16 | 16 | 8 | 8 | 16 | 8 | 8 |
| 4 | **5** | 16 | 32 | 3 | 3 | 3 | 3 | 3 | 3 |
| 5 | **6** | 16 | 16 | 32 | 256 | 256 | 16 | 2 | 2 |
| 6 | **7** | 2 | 2 | 64 | 4 | 32 | 32 | 16 | 16 |
| 7 (game) | **8** | 32 | 32 | 32 | 16 | 16 | 16 | 16 | 16 |
| 8 (remix) | **9** | 2 | 41 | 42 | 40 | 7 | 7 | 7 | 1 |

**C=** steps parameter 8, the tune, through 8 values, 9 once the first stage of the puzzle
is solved and 10 once the second is.

- Before the first stage, an app plays the tune of its own number whatever is chosen.
- From then on, starting an app loads the tune chosen on the title (`$0FE8` to `$0BF1`).
- The title, the game and the remix tool set the choice back to the loaded tune when they
  start, so a choice made in an app does not outlast it.

`python -m tools.probe tunes` shows which tune each choice loads.
