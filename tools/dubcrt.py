"""Operating dubcrt.crt: its state variables, keys, game and title puzzle."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterator
from typing import NamedTuple

import numpy as np
from jennings.devices.mpu6502 import MPU
from vagrant_moses import Machine, NativeSid, memmap, roms
from vagrant_moses.inputs import JOY_DOWN, JOY_FIRE, JOY_LEFT, JOY_RIGHT, JOY_UP
from vagrant_moses.monitor import EmuMon
from vagrant_moses.runlog import RunLog

FRAME = memmap.PAL.cycles_per_frame

TITLE, GAME, REMIX = 9, 7, 8
# Where the resident program with its music player, and the running app, lie.
CODE_AREAS = ((0x0801, 0x1800), (0xC000, 0xD000))
# The resident program's cold start, which the title's exit graphics overwrite; its
# main loop; and the jump tables of the player and of the running app.
START = 0x0801
ENTRIES = {
    0x0852: "dispatch",
    0x1000: "tune_init",
    0x1003: "tune_play",
    0x1006: "tune_step",
    0xC000: "app_init",
    0xC003: "app_irq",
    0xC006: "app_main",
}
# The code that unpacks: the boot stub in page 1, and the resident depacker.
UNPACKERS = ((0x0100, 0x0200), (0x0E00, 0x0F00))
PARAM_KEYS = "F1 F3 F5 F7 CRSRUD CRSRLR LSHIFT RSHIFT CBM".split()
TUNE = 8
CELLS = 9

SCREEN = 0x0400
# The resident dispatcher's variables.
LOADED_TUNE = 0x0BF1
APP = 0x0BF2
FIRST_BOOT = 0x0CAE
KEY_CELLS = 0x0CD3
LIMITS = 0x0FD0
PARAMS = 0x0FE0
GRID = 0x0FF0
PICKUPS = 0x0FFB
ROTATIONS = 0x0FFD
GATE = 0x0FFE
RUN_STATE = 0x0FFF
RUNNING = 1
# The limits with which the boot animation turns the key scan off.
KEYS_OFF = b"\xbe\xef"

# In the title: pickups spent since the last rotation, and the solved grids.
SPENT = 0xC24D
STAGES = (0xC029, 0xC032)
PICKUPS_PER_ROTATION = 4
ALL_ROTATIONS = 12

# In the game: whether the map is up, the lives left after this one, the player's
# column, row and jump, and the moves of the actors from slot X on.
MAP_STATE, MAP_READY = 0xC385, 2
LIVES, GAME_OVER = 0xC426, 0x80
PLAYER = (0xC865, 0xC86D, 0xC6FA, 0xC6FB, 0xC6FE)
PLAYER_SLOT, PLAYER_TIMER, PLAYER_PERIOD = 2, 0xC88D, 0xC895
MOVE_ACTORS, MOVE_CYCLES = 0xC429, 10_000
JOYSTICK = 0xDC00

_BOOT, _SWITCH, _STEP, _MAP = 40, 20, 60, 10
_WALK = (0, JOY_LEFT, JOY_RIGHT)
MOVES = (*_WALK, JOY_UP, JOY_DOWN, *(JOY_FIRE | walk for walk in _WALK))


class Move(NamedTuple):
    """The joystick held for one of the player's moves, the columns and rows it moved
    the player, and whether it lost a life."""

    joystick: int
    columns: int
    rows: int
    lost: bool


def power_on(crt: bytes) -> Machine:
    """A native C64 with ``crt`` attached, at reset."""
    images = roms.load_roms(("kernal", "basic", "chargen"))
    sids = {memmap.SID_BASE: NativeSid("6581")}
    machine = Machine(sids=sids, roms=images, backend="native")
    machine.attach_cartridge(crt)
    machine.reset()
    return machine


class Dubcrt(EmuMon):
    """The monitor of a machine with the cartridge, driven through its keyboard and
    joystick. Its waits run the machine, never the host's clock.

    ``log`` marks what ran of the code now loaded, from when it started, and if
    ``writers`` what last stored to each byte."""

    def __init__(self, crt: bytes, writers: bool = False) -> None:
        super().__init__(power_on(crt))
        self.record(writers)

    @property
    def log(self) -> RunLog:
        """The record of what ran."""
        return self.on_run

    def peek(self, addr: int, count: int = 1) -> bytes:
        """``count`` bytes of RAM at ``addr``."""
        return bytes(self.m.ram[addr : addr + count])

    def poke(self, addr: int, data: bytes) -> None:
        """Set RAM at ``addr``."""
        self.m.ram[addr : addr + len(data)] = data

    def byte(self, addr: int) -> int:
        """The byte of RAM at ``addr``."""
        return self.m.ram[addr]

    @property
    def app(self) -> int:
        """The running app: 0-6 the visualizers, or GAME, REMIX or TITLE."""
        return self.byte(APP)

    @property
    def gate(self) -> int:
        """How many of the puzzle's stages are solved."""
        return self.byte(GATE)

    @property
    def grid(self) -> bytes:
        """The nine tiles' rotations, by row."""
        return self.peek(GRID, CELLS)

    @property
    def screen(self) -> bytes:
        """The screen codes of the title's and the game's text screen."""
        return self.peek(SCREEN, 1000)

    def _running(self) -> bool:
        return self.byte(RUN_STATE) == RUNNING

    def boot(self) -> None:
        """Run from reset, through the boot animation, to the title."""
        self.wait_until(
            lambda: self._running()
            and self.app == TITLE
            and self.peek(LIMITS, 2) != KEYS_OFF,
            _BOOT,
            "title",
        )
        self.log.executed[:] = False

    def switch(self, key: str) -> int:
        """Hold ``key`` until the running app ends; the app that then starts."""
        with self.held(key):
            self.wait_until(lambda: not self._running(), _SWITCH, f"{key} ends the app")
        self.wait_until(self._running, _SWITCH, f"{key} starts an app")
        self.log.executed[slice(*CODE_AREAS[1])] = False
        return self.app

    def launch(self, app: int) -> None:
        """Start ``app`` from the title."""
        started = self.switch(str(app + 1))
        if started != app:
            raise RuntimeError(f"key {app + 1} started app {started}")

    def leave(self) -> None:
        """Return to the title."""
        if self.app != TITLE and self.switch("SPACE") != TITLE:
            raise RuntimeError(f"SPACE started app {self.app}")

    def cycle_param(self, param: int) -> list[int]:
        """Hold ``param``'s key until its value comes round; the values it took."""
        values = [self.byte(PARAMS + param)]
        with self.held(PARAM_KEYS[param]):
            # The key scan runs once a frame and sets the tune parameter's limit.
            self.run_cycles(2 * FRAME)
            while self.byte(LIMITS + param):
                self.wait_until(
                    lambda: self.byte(PARAMS + param) != values[-1],
                    _STEP,
                    f"{PARAM_KEYS[param]} changes its parameter",
                )
                value = self.byte(PARAMS + param)
                if value == values[0]:
                    break
                values.append(value)
        return values

    def choose_tune(self, tune: int) -> None:
        """Hold C= until ``tune`` is chosen."""
        if self.byte(PARAMS + TUNE) != tune:
            with self.held(PARAM_KEYS[TUNE]):
                self.wait_until(
                    lambda: self.byte(PARAMS + TUNE) == tune, _STEP, f"tune {tune}"
                )

    def start_game(self) -> None:
        """Run until the game has drawn its map, then press fire."""
        self.wait_until(lambda: self.byte(MAP_STATE) == MAP_READY, _MAP, "map")
        self.m.set_joystick(2, JOY_FIRE)
        self.wait_until(lambda: not self.byte(LIVES) & GAME_OVER, _MAP, "game")
        self.m.set_joystick(2, 0)

    def move(self, joystick: int) -> None:
        """Hold ``joystick`` for one of the player's moves."""
        self.m.set_joystick(2, joystick)
        self.run_cycles(self._move_cycles())
        self.m.set_joystick(2, 0)

    def _move_cycles(self) -> int:
        return (self.byte(PLAYER_PERIOD) + 1) * FRAME

    def route(self) -> list[int]:
        """The fewest moves from here to one more pickup, or if none is within reach
        to the loss of this life, the enemies standing still.

        A breadth-first search over the player's states, whose transitions are the
        game's own move routine run on a copy of memory."""
        cpu = MPU(memory=bytearray(self.m.ram))
        ram = cpu.memory
        have, lives = ram[PICKUPS], ram[LIVES]
        start = tuple(ram[at] for at in PLAYER)
        queue, seen, loss = deque([(start, ())]), {start}, ()
        while queue:
            state, path = queue.popleft()
            for joystick in MOVES:
                for at, value in zip(PLAYER, state):
                    ram[at] = value
                ram[PLAYER_TIMER], ram[LIVES] = 0, lives
                ram[JOYSTICK] = ~joystick & 0x7F
                cpu.x = PLAYER_SLOT
                cpu.run_to_rts(MOVE_ACTORS, 0, MOVE_CYCLES)
                after, moves = tuple(ram[at] for at in PLAYER), (*path, joystick)
                if ram[PICKUPS] != have:
                    return list(moves)
                if ram[LIVES] != lives:
                    loss = loss or moves
                elif after not in seen:
                    seen.add(after)
                    queue.append((after, moves))
        return list(loss) or [0]

    def play(self, count: int) -> Iterator[Move]:
        """Play the running game until ``count`` pickups are held, yielding each move."""
        self.start_game()
        while self.byte(PICKUPS) < count:
            lives = self.byte(LIVES)
            for joystick in self.route():
                before = [self.byte(at) for at in PLAYER[:2]]
                self.move(joystick)
                after = [self.byte(at) for at in PLAYER[:2]]
                lost = self.byte(LIVES) != lives
                yield Move(joystick, *np.subtract(after, before).tolist(), lost)
                if lost:
                    break
            if self.byte(LIVES) & GAME_OVER:
                self.wait_until(
                    lambda: self.byte(MAP_STATE) != MAP_READY, _MAP, "new map"
                )
                self.start_game()

    def pickups_needed(self) -> int:
        """The pickups that free every rotation, brought to the title at once."""
        return PICKUPS_PER_ROTATION * (ALL_ROTATIONS - self.byte(ROTATIONS))

    def rotations(self, target: bytes) -> dict[int, int]:
        """``{app: turns}`` that take the grid to ``target``, centre apart."""
        span = self.byte(ROTATIONS) - 1
        cells = self.peek(KEY_CELLS, CELLS - 1)
        if max(target[cell] for cell in cells) > span:
            raise ValueError(f"the tiles only turn through 1-{span}")
        grid = self.grid
        return {a: (target[c] - grid[c]) % span for a, c in enumerate(cells)}

    def turn(
        self, target: bytes, progress: Callable[[int], object] = lambda _: None
    ) -> None:
        """Turn the tiles to ``target`` by visiting their apps from the title."""
        for app, turns in self.rotations(target).items():
            for _ in range(turns):
                self.launch(app)
                self.leave()
                progress(1)

    def stage(self, number: int) -> bytes:
        """The grid that solves stage ``number`` (0 or 1), from the title's code."""
        return self.peek(STAGES[number], CELLS)


def unlocked(session: Dubcrt) -> Iterator[tuple[str, Dubcrt]]:
    """Boot to the title, then start each app straight from there, the gate poked open
    for the remix tool, yielding its name and its own copy of the machine."""
    session.boot()
    yield "title", session.clone()
    for app in range(TITLE):
        twin = session.clone()
        if app == REMIX:
            twin.poke(GATE, bytes([len(STAGES)]))
        twin.launch(app)
        yield f"app{app}", twin


def tour(session: Dubcrt) -> Iterator[tuple[str, Dubcrt]]:
    """Boot to the title, then start one app after another from it, yielding each
    one's name, and ``session``, as it starts running. The puzzle is solved on the
    way, its pickups granted."""
    session.boot()
    yield "title", session
    for app in range(REMIX):
        session.launch(app)
        yield f"app{app}", session
        if app == GAME:
            session.poke(PICKUPS, bytes([session.pickups_needed()]))
        session.leave()
    for number in range(len(STAGES)):
        session.turn(session.stage(number))
    session.launch(REMIX)
    yield f"app{REMIX}", session


NAMES = ("title", *(f"app{app}" for app in range(REMIX + 1)))
