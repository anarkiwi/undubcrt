"""Write each ROM bank of the cartridge to a file.

python -m tools.banks [--out build/banks]
"""

from __future__ import annotations

from vagrant_moses.cartridge import read_crt

from tools import cli


def main(argv: list[str] | None = None) -> None:
    """Command line entry point."""
    args = cli.parser(__doc__, "build/banks").parse_args(argv)
    out = cli.directory(args.out)
    for chip in read_crt(args.crt.read_bytes()).chips:
        path = out / f"bank{chip.bank}.bin"
        path.write_bytes(chip.data)
        print(f"{path}: ${chip.addr:04X}, {len(chip.data)} bytes")


if __name__ == "__main__":
    main()
