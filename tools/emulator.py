"""A cartridge running on vagrant-moses' cycle-exact C64.

Every wait of a ``Session`` runs the machine, so what it does depends only on the
cartridge and the calls made.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import numpy as np
from vagrant_moses import Machine, NativeSid, memmap, roms
from vagrant_moses.cartridge import chips_at
from vagrant_moses.machine import ACCESS_CHIPS
from vagrant_moses.monitor import EmuMon
from vagrant_moses.raster import capture
from vagrant_moses.video import render
from vice_driver.display import write_png
from vice_driver.keys import lookup

HZ = memmap.PAL.clock_hz
FRAME = memmap.PAL.cycles_per_frame
_RAM = ACCESS_CHIPS.index("ram")

# Colodore, by VIC-II colour index.
PALETTE = np.frombuffer(
    bytes.fromhex(
        "000000 ffffff 813338 75cec8 8e3c97 56ac4d 2e2c9b edf171"
        "8e5029 553800 c46c71 4a4a4a 7b7b7b a9ff9f 706deb b2b2b2"
    ),
    np.uint8,
).reshape(16, 3)


class Session:
    """A machine with ``crt`` attached, at reset.

    ``executed`` marks the RAM addresses whose instructions ran since the caller last
    cleared it. In a ``trace`` session ``writer`` holds the address of the instruction
    that last stored to each byte of RAM, or -1."""

    def __init__(self, crt: bytes, trace: bool = False) -> None:
        images = roms.load_roms(("kernal", "basic", "chargen"))
        self.chargen = images[memmap.CHARGEN_BASE]
        sids = {memmap.SID_BASE: NativeSid("6581")}
        machine = Machine(sids=sids, roms=images, backend="native")
        machine.attach_cartridge(crt)
        machine.reset()
        self.trace = trace
        self.executed = np.zeros(0x10000, bool)
        self.writer = np.full(0x10000, -1)
        self._watch(EmuMon(machine))

    def _watch(self, monitor: EmuMon) -> None:
        """Record what ``monitor`` runs; a cloned machine has no access log armed."""
        self.monitor = monitor
        monitor.on_run = self.record
        if self.trace:
            self.machine.access_arm()

    @property
    def machine(self) -> Machine:
        """The machine the monitor runs."""
        return self.monitor.m

    def fork(self) -> Session:
        """An independent copy that runs identically from here."""
        twin = copy.copy(self)
        twin.executed, twin.writer = self.executed.copy(), self.writer.copy()
        # pylint: disable-next=protected-access
        twin._watch(self.monitor.clone())
        return twin

    def monotonic(self) -> float:
        """Emulated seconds since power-on."""
        return self.monitor.clock.monotonic()

    def sleep(self, seconds: float) -> None:
        """Run for ``seconds`` of emulated time."""
        self.monitor.clock.sleep(seconds)

    def run(self, cycles: int) -> None:
        """Run for ``cycles``, recording what executes."""
        self.monitor.run_cycles(cycles)

    def record(self, machine: Machine) -> None:
        """Record what ``machine`` ran since its rings were last read."""
        history = machine.history_array()
        pc = history["pc"]
        self.executed[pc[chips_at(pc, history["mapping"]) == _RAM]] = True
        if self.trace:
            rows, dropped = machine.access_array()
            if dropped:
                raise RuntimeError(f"{dropped} accesses were not recorded")
            kept = rows["write"] & ~rows["dummy"] & (rows["chip"] == _RAM)
            self.writer[rows["addr"][kept]] = rows["pc"][kept]

    def until(self, ready: Callable[[], bool], timeout: float, what: str) -> None:
        """Run until ``ready()``, tested once a frame."""
        end = self.monotonic() + timeout
        while not ready():
            if self.monotonic() >= end:
                raise TimeoutError(f"{what}: not after {timeout} emulated seconds")
            self.run(FRAME)

    @contextmanager
    def held(self, key: str) -> Iterator[None]:
        """Hold ``key`` for the body."""
        row, col = lookup(key)
        self.monitor.keymatrix_set([(row, col, 1)])
        try:
            yield
        finally:
            self.monitor.keymatrix_set([(row, col, 0)])

    def joystick(self, bits: int) -> None:
        """Hold ``bits`` (``vagrant_moses.inputs.JOY_*``) on control port 2."""
        self.machine.set_joystick(2, bits)

    def peek(self, addr: int, count: int = 1) -> bytes:
        """``count`` bytes of RAM at ``addr``."""
        return bytes(self.machine.ram[addr : addr + count])

    def memory(self) -> bytes:
        """The 64K the CPU sees, read without side effects."""
        return self.monitor.mem_get(0, 0xFFFF)

    def poke(self, addr: int, data: bytes) -> None:
        """Set RAM at ``addr``."""
        self.machine.ram[addr : addr + len(data)] = data

    def pixels(self) -> np.ndarray:
        """The next complete frame's 200 by 320 colour indices, borders excluded."""
        # The scanout recorder replaces the access capture, so it runs on a copy.
        machine = self.machine.clone()
        return np.asarray(render(capture(machine, chargen=self.chargen)).pixels)

    def screengrab(self, path: Path) -> None:
        """Write the next complete frame, borders excluded, to ``path`` as a PNG."""
        pixels = self.pixels()
        height, width = pixels.shape
        write_png(str(path), width, height, PALETTE[pixels].tobytes())
