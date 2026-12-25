"""Dump the 64K the CPU sees at the title and in every app.

python -m tools.dump [--out build/ram] [--seconds 10]
"""

from __future__ import annotations

from tqdm import tqdm

from tools import cli
from tools.dubcrt import NAMES, Dubcrt, tour


def main(argv: list[str] | None = None) -> None:
    """Command line entry point."""
    parser = cli.parser(__doc__, "build/ram")
    parser.add_argument("--seconds", type=float, default=10, help="run each app for")
    args = parser.parse_args(argv)
    out = cli.directory(args.out)
    visits = tour(Dubcrt(args.crt.read_bytes()))
    for name, session in tqdm(visits, total=len(NAMES), unit="app"):
        session.clock.sleep(args.seconds)
        (out / f"{name}.bin").write_bytes(session.mem_get(0, 0xFFFF))


if __name__ == "__main__":
    main()
