"""Debug the running cartridge, at the title or in an app, by its names.

    python -m tools.debug [--do CMDS] [title | app0 ... app8]

The debugger is ``jennings-handler``'s; without ``--do`` or ``--script`` it reads
commands from stdin."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from jennings_handler import debug, live
from jennings_handler.session import Session

from tools import cli, dubcrt
from tools.dubcrt import ENTRIES, NAMES, START, Dubcrt, unlocked

LABELS = {
    START: "start",
    **ENTRIES,
    dubcrt.LOADED_TUNE: "loaded_tune",
    dubcrt.APP: "app",
    dubcrt.FIRST_BOOT: "first_boot",
    dubcrt.KEY_CELLS: "key_cells",
    dubcrt.LIMITS: "limits",
    dubcrt.PARAMS: "params",
    dubcrt.GRID: "grid",
    dubcrt.PICKUPS: "pickups",
    dubcrt.ROTATIONS: "rotations",
    dubcrt.GATE: "gate",
    dubcrt.RUN_STATE: "run_state",
}


def main(argv: list[str] | None = None) -> int:
    """Command line entry point."""
    parser = cli.parser(__doc__)
    parser.add_argument("app", nargs="?", choices=NAMES, default=NAMES[0])
    debug.console_options(parser)
    args = parser.parse_args(argv)
    visits = unlocked(Dubcrt(args.crt.read_bytes()))
    machine = next(session.machine for name, session in visits if name == args.app)
    with tempfile.TemporaryDirectory() as workdir:
        if not args.annotations:
            args.annotations = Path(workdir) / "names.json"
            live.ram_notes(LABELS).save(args.annotations)
        return debug.console(Session(machine), args)


if __name__ == "__main__":
    sys.exit(main())
