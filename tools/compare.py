"""Compare RAM dumps of the cartridge with the native machine's memory.

    python -m tools.compare [--unlocked] DUMP...

Each 64K dump is of the app its own state names. The machine is taken to that app as
``tools.dump`` does, and every differing byte is put down to what last stored to it:

code      an instruction byte as unpacked: the dumps disagree
unpacked  any other byte as unpacked from the cartridge: likewise
io        a chip register, or the CPU port
power-on  nothing: RAM keeps what the machine powers on with
written   the running program, whose variables, screen and patched operands move on

Exits with status 1 if a ``code`` or ``unpacked`` byte differs."""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from dejennings import Klass
from tqdm import tqdm

from tools import cli
from tools.disasm import app_listing
from tools.dubcrt import APP, ENTRIES, NAMES, TITLE, UNPACKERS, Dubcrt, tour, unlocked

CAUSES = ("code", "unpacked", "io", "power-on", "written")
EXACT = CAUSES[:2]
# The title's exit effect stores to the screen at an offset taken from the raster, up
# to 15 bytes past its last page: over the cold start, which has run by then.
SPILL = (0x0800, 0x080F)


def causes(session: Dubcrt) -> np.ndarray:
    """The index in ``CAUSES`` that each address's differences have now."""
    writer = session.log.writer
    klass = app_listing(session, ENTRIES).klass
    unpacked = np.any([(writer >= lo) & (writer < hi) for lo, hi in UNPACKERS], axis=0)
    code = klass & (Klass.OPCODE | Klass.OPERAND) != 0
    address = np.arange(0x10000)
    io = (address < 2) | (address >= 0xD000) & (address < 0xE000)
    spill = (address >= SPILL[0]) & (address < SPILL[1])
    kinds = {
        "io": io,
        "power-on": writer < 0,
        "written": ~unpacked | spill,
        "code": code,
        "unpacked": ~code,
    }
    return np.select(list(kinds.values()), [CAUSES.index(kind) for kind in kinds])


def main(argv: list[str] | None = None) -> int:
    """Command line entry point."""
    parser = cli.parser(__doc__)
    parser.add_argument("dumps", nargs="+", type=Path)
    parser.add_argument(
        "--unlocked",
        action="store_true",
        help="the dumps' apps were each started straight from the first title",
    )
    parser.add_argument(
        "--seconds",
        type=float,
        default=10,
        help="run each app for, at least as long as the dumps' had run",
    )
    args = parser.parse_args(argv)
    dumps = defaultdict(list)
    for path in args.dumps:
        data = path.read_bytes()
        if len(data) != 0x10000 or data[APP] > TITLE:
            parser.error(f"{path} is not a 64K dump of a running app")
        dumps["title" if data[APP] == TITLE else f"app{data[APP]}"].append((path, data))

    failed = False
    visit = unlocked if args.unlocked else tour
    visits = visit(Dubcrt(args.crt.read_bytes(), writers=True))
    for name, session in tqdm(visits, total=len(NAMES), unit="app"):
        session.clock.sleep(args.seconds)
        if name not in dumps:
            continue
        cause = causes(session)
        ours = np.frombuffer(session.mem_get(0, 0xFFFF), np.uint8)
        for path, data in dumps.pop(name):
            differs = np.frombuffer(data, np.uint8) != ours
            counts = [
                f"{label} {np.count_nonzero(differs & (cause == i))}"
                f"/{np.count_nonzero(cause == i)}"
                for i, label in enumerate(CAUSES)
            ]
            tqdm.write(f"{path.name} {name}: differing {', '.join(counts)}")
            wrong = np.flatnonzero(differs & (cause < len(EXACT)))
            failed |= wrong.size > 0
            if wrong.size:
                tqdm.write(f"  first: {' '.join(f'${a:04X}' for a in wrong[:8])}")
        if not dumps:
            break
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
