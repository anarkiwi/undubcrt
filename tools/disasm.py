"""Disassemble the cartridge: its boot code, and the code of the title and each app.

    python -m tools.disasm [--out build/asm] [NAME ...]

Descent starts from the entry points and from every address that ran. Each file is
ACME source that assembles back to the bytes it was made from."""

from __future__ import annotations

from collections.abc import Iterator

import dejennings as dj
import numpy as np
from tqdm import tqdm
from vagrant_moses.cartridge import read_crt

from tools import cli
from tools.dubcrt import CODE_AREAS, ENTRIES, NAMES, START, Dubcrt, unlocked
from tools.emulator import Session

ROML = 0x8000
# The CPU port the resident program runs with: I/O and RAM, no ROM.
IO_PORT = 0x35


def boot_copy(crt: bytes) -> dj.Copy:
    """The block of bank 0 that the cartridge's cold start copies to RAM and runs."""
    session = Session(crt)
    machine = session.machine
    machine.copies_arm()
    session.until(session.executed.any, 5, "code in RAM")
    ran = int(np.flatnonzero(session.executed)[0])
    source = {c.dst: c.src for c in machine.copies() if c.src_chip == "roml"}
    end = ran
    while source.get(end) == source[ran] + end - ran:
        end += 1
    return dj.Copy(source[ran], ran, end - ran)


def boot_listing(crt: bytes) -> dj.Listing:
    """Bank 0, from the cold and warm start vectors at its head."""
    bank = next(chip.data for chip in read_crt(crt).chips if chip.bank == 0)
    copy = boot_copy(crt)
    cold, warm = (int.from_bytes(bank[at : at + 2], "little") for at in (0, 2))
    return dj.descend(
        dj.load_bytes(bank, base=ROML),
        {cold: "cold", warm: "warm", copy.dst: "boot_stub"},
        copies=[copy],
        names={copy.dst: "boot_stub"},
    )


def app_listing(session: Dubcrt, entries: dict[int, str]) -> dj.Listing:
    """The resident program and the app now in memory, from ``{address: name}``."""
    memory = session.peek(0, 0x10000)
    image = dj.load_bytes(memory[slice(*CODE_AREAS[0])], base=CODE_AREAS[0][0])
    for low, high in CODE_AREAS[1:]:
        image.place(low, memory[low:high])
    return dj.descend(
        image,
        dict(entries),
        oracle=dj.Oracle(executed=frozenset(np.flatnonzero(session.executed).tolist())),
        ports=dict.fromkeys(entries, IO_PORT),
        names=entries,
    )


def listings(crt: bytes, seconds: float) -> Iterator[tuple[str, dj.Listing]]:
    """``(name, listing)`` of the boot code, the title and each app, the apps after
    running for ``seconds``."""
    yield "bank0", boot_listing(crt)
    entries = {START: "start", **ENTRIES}
    for name, session in unlocked(Dubcrt(crt)):
        session.sleep(seconds)
        yield name, app_listing(session, entries)
        entries = ENTRIES


def main(argv: list[str] | None = None) -> None:
    """Command line entry point."""
    parser = cli.parser(__doc__, "build/asm")
    names = ("bank0", *NAMES)
    parser.add_argument("names", nargs="*", metavar="NAME", help=", ".join(names))
    parser.add_argument("--seconds", type=float, default=5, help="run each app for")
    args = parser.parse_args(argv)
    if unknown := set(args.names) - set(names):
        parser.error(f"no such listing: {', '.join(sorted(unknown))}")
    out = cli.directory(args.out)
    wanted = args.names or names
    made = listings(args.crt.read_bytes(), args.seconds)
    for name, listing in tqdm(made, total=len(names), unit="listing"):
        if name in wanted:
            source = dj.source(listing)
            dj.roundtrip(listing, source)
            (out / f"{name}.asm").write_text(source, "utf-8")


if __name__ == "__main__":
    main()
