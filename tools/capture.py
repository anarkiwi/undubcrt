"""Photograph the walkthrough of SECRET.md, playing it with keys and joystick only.

python -m tools.capture [--out img]
"""

from __future__ import annotations

from collections.abc import Iterator

from tqdm import tqdm
from vagrant_moses.video import screenshot

from tools import cli
from tools.dubcrt import GAME, REMIX, Dubcrt

SHOTS = "01_title 02_game 03_scrambled 04_stage1 05_reveal 06_secret".split()
# An unsolved board to show, its centre as the cartridge leaves it.
SCRAMBLED = bytes.fromhex("070a0309000b050806")
PICKUP = 0x24
CREDIT = "ORGANIZATION BY RAY MANTA"
# Emulated seconds for the title to recolour its lines, or an app to draw itself.
RECOLOUR, DRAW = 30, 5


def credited(session: Dubcrt) -> bool:
    """Whether the whole of ``CREDIT`` has scrolled into view."""
    text = "".join(chr(code | 0x40 if code < 0x20 else code) for code in session.screen)
    return CREDIT in text


def photograph(crt: bytes) -> Iterator[tuple[str, Dubcrt]]:
    """``(shot, session)`` as each of ``SHOTS`` is on the screen."""
    session = Dubcrt(crt)
    session.boot()
    yield SHOTS[0], session

    session.launch(GAME)
    best = session.clone()
    for _ in session.play(session.pickups_needed()):
        if session.screen.count(PICKUP) > best.screen.count(PICKUP):
            best = session.clone()
    yield SHOTS[1], best
    session.leave()

    scrambled = session.clone()
    scrambled.turn(SCRAMBLED)
    yield SHOTS[2], scrambled

    session.turn(session.stage(0))
    session.clock.sleep(RECOLOUR)
    yield SHOTS[3], session

    session.turn(session.stage(1))
    session.clock.sleep(RECOLOUR)
    session.wait_until(lambda: credited(session), 60, CREDIT)
    yield SHOTS[4], session

    session.launch(REMIX)
    session.clock.sleep(DRAW)
    yield SHOTS[5], session


def main(argv: list[str] | None = None) -> None:
    """Command line entry point."""
    args = cli.parser(__doc__, "img").parse_args(argv)
    out = cli.directory(args.out)
    shots = photograph(args.crt.read_bytes())
    for name, session in tqdm(shots, total=len(SHOTS), unit="shot"):
        screenshot(session.m, out / f"{name}.png")


if __name__ == "__main__":
    main()
