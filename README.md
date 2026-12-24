# undubcrt

`dubcrt.crt` is a 4-bank Magic Desk C64 cartridge (© 2016 GOTO80) holding seven music
visualizers, a game, and a hidden remix tool. This documents its controls and how to
reach the hidden tool, with the tools that show each finding by running the cartridge on
[vagrant-moses](https://github.com/anarkiwi/vagrant-moses).

![title screen](img/01_title.png)

## Controls

After a boot animation the cartridge shows its title. Number keys start apps from there:

| Key | App |
|-----|-----|
| **1**–**7** | music visualizers |
| **8** | the game |
| **9** | the **defMON** remix tool, locked until the puzzle is solved |
| **SPACE** | back to the title |

In an app, holding a key steps one of its parameters (colours, speeds, waveforms) through
its range:

| Key | Param | Key | Param |
|-----|-------|-----|-------|
| **F1** | 0 | **CRSR ←→** | 5 |
| **F3** | 1 | **Left Shift** | 6 |
| **F5** | 2 | **Right Shift** | 7 |
| **F7** | 3 | **C=** | 8, the tune |
| **CRSR ↑↓** | 4 | | |

Each app starts with its own tune until the puzzle's first stage is solved. From then on
**C=** on the title picks the tune, shown as the digit that falls down the screen, that
the next app plays. The ranges are in [docs/controls.md](docs/controls.md).

The game is played with a joystick in port 2: left and right walk, up and down climb
ladders, and fire starts a game and jumps. The `$` pickups arm the title's puzzle.

![the game](img/02_game.png)

## The remix tool

Solving the pipe puzzle on the title unlocks it: [docs/secret.md](docs/secret.md).

![the remix tool](img/06_secret.png)

## Tools

They need Python 3.12 or later and your own `dubcrt.crt` in the repository root.

```sh
pip install -r requirements.txt
python -m tools.probe puzzle   # unlock the remix tool with keys and joystick only
python -m tools.disasm         # disassemble the boot code, the title and every app
```

[docs/tools.md](docs/tools.md) describes them all. The cartridge, and the banks, dumps and
disassembly made from it, are copyrighted and not tracked.
