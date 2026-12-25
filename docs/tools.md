# Tools

Every tool runs from the repository root as `python -m tools.NAME`, reads `dubcrt.crt`
there unless `--crt` names another file, and prints its options with `--help`.

| Tool | What it does |
|------|--------------|
| `banks` | writes the four ROM banks to `build/banks/` |
| `dump` | writes the 64K the CPU sees at the title and in every app to `build/ram/` |
| `compare` | explains each difference between RAM dumps and the native machine |
| `disasm` | writes the disassembly to `build/asm/` |
| `probe controls` | the values each parameter key steps through |
| `probe tunes` | the tune loaded by each choice on the title |
| `probe game` | what each joystick direction does, from playing the game |
| `probe puzzle` | unlocks the remix tool with keys and joystick only |
| `probe gates` | every instruction that stores to the puzzle's variables |
| `debug` | opens a debugger at the title or an app, with the cartridge's names |
| `capture` | takes the screengrabs in `img/` |

`tools/emulator.py` runs the cartridge on vagrant-moses' native C64. Its waits advance the
machine, never the host's clock, so a run is reproducible. `tools/dubcrt.py` names the
cartridge's variables and operates its keys, game and puzzle.

## Debugging

`debug` starts an app as `disasm` does, the remix tool's gate poked open, and runs
[jennings-handler](https://github.com/anarkiwi/jennings-handler)'s debugger there. The
names of the entry points and variables work wherever a command takes an address:

```sh
python -m tools.debug app8 --do "break app_irq; run; dis app_irq 8; back 3; who gate"
```

Without `--do` or `--script` it reads commands from stdin; `help` lists them.

## Comparing dumps

`compare` takes the machine to the app a dump is of, and puts each differing byte down to
what last stored to it: the unpacker, the running program, a chip, or nothing since
power-on. Code and data as unpacked must match exactly; the rest is state that moves on as
the program runs. By default the machine visits the apps in turn, as `dump` does; pass
`--unlocked` for dumps of apps each started straight from the first title, the gate poked
open for the remix tool. What one app leaves behind stays in memory where the next does not
unpack over it. `--seconds` must be at least as long as the dumped app had run, so that
every variable the program sets has been set.

## Disassembly

Most of the code is visible only once it has been unpacked:

| Address | Contents |
|---------|----------|
| `$8000` in bank 0 | cold start, which copies `$806F` to `$0100` and runs it |
| `$0100` | boot stub: copies the banks to RAM and unpacks the resident program |
| `$0801` | start of the resident program; the title's exit effect draws over it |
| `$0852` | dispatcher: unpacks a tune and an app, and calls the app |
| `$0987` | wait for blanking and clear the display |
| `$09FF` | raster interrupt, with the player call and keyboard scan |
| `$0E00` | depacker |
| `$1000` | music player, then its tune at `$1800` |
| `$C000` | the running app: jumps to its init, interrupt and main routines |

`disasm` writes `bank0.asm`, `title.asm` and `app0.asm` to `app8.asm`. Each app's file has
the resident program as it stands with that app loaded. The disassembler, `dejennings`,
descends from the entry points and from every address that ran, and each file is
assembled again and compared with the bytes it came from before it is written.

The title and its puzzle are unpacked from resource 19, the boot animation from resource
32, and app *n* from resource 10 + *n*.

## Tests

```sh
pip install -r requirements-dev.txt
pytest -n auto --dist=worksteal --cov
```

The tests assemble a small Magic Desk cartridge with the same memory map
(`tests/cartridge.py`) and run every tool on it. Those that need the real cartridge are
skipped when `dubcrt.crt` is not in the repository root.
