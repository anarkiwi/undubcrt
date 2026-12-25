"""Demonstrate the cartridge's controls and its puzzle.

python -m tools.probe controls   the values every parameter key steps through
python -m tools.probe tunes      the tune the next app plays, chosen on the title
python -m tools.probe game       what the joystick does, from playing the game
python -m tools.probe puzzle     unlock the remix tool by input alone
python -m tools.probe gates      the code that stores to the puzzle's variables
"""

from __future__ import annotations

from collections import Counter, defaultdict

from dejennings.xref import xrefs
from tqdm import tqdm
from vagrant_moses.inputs import JOY_DOWN, JOY_FIRE, JOY_LEFT, JOY_RIGHT, JOY_UP

from tools import cli, dubcrt
from tools.disasm import listings
from tools.dubcrt import GAME, NAMES, PARAM_KEYS, REMIX, STAGES, TITLE, Dubcrt, unlocked

GATES = {
    "first boot": dubcrt.FIRST_BOOT,
    "pickups": dubcrt.PICKUPS,
    "rotations": dubcrt.ROTATIONS,
    "gate": dubcrt.GATE,
}
JOY_NAMES = {
    JOY_FIRE: "fire",
    JOY_LEFT: "left",
    JOY_RIGHT: "right",
    JOY_UP: "up",
    JOY_DOWN: "down",
}


def controls(crt: bytes) -> dict[str, list[list[int]]]:
    """``{app: values}``: what each parameter takes while its key is held."""
    found = {}
    print(f"{'app':6}{'key':5}{''.join(f'{key:>8}' for key in PARAM_KEYS)}")
    for name, session in tqdm(unlocked(Dubcrt(crt)), total=len(NAMES), unit="app"):
        if session.app == TITLE:
            continue
        found[name] = [session.cycle_param(param) for param in range(len(PARAM_KEYS))]
        counts = "".join(f"{len(values):8}" for values in found[name])
        tqdm.write(f"{name:6}{session.app + 1:<5}{counts}")
    return found


def tunes(crt: bytes) -> dict[int, list[int]]:
    """``{gate: tunes}``: the tune app 0 loads after each choice made on the title."""
    title = Dubcrt(crt)
    title.boot()
    found = {}
    for gate in tqdm(range(len(STAGES) + 1), unit="gate"):
        title.poke(dubcrt.GATE, bytes([gate]))
        found[gate] = []
        for tune in title.clone().cycle_param(dubcrt.TUNE):
            session = title.clone()
            session.choose_tune(tune)
            session.launch(0)
            found[gate].append(session.byte(dubcrt.LOADED_TUNE))
        tqdm.write(f"gate {gate}: choices 0-{len(found[gate]) - 1} load {found[gate]}")
    return found


def played(session: Dubcrt, count: int) -> dict[str, Counter]:
    """Play the game for ``count`` pickups; how often each joystick input moved the
    player by which columns and rows."""
    moves = defaultdict(Counter)
    with tqdm(total=count, unit="pickup") as done:
        for move in session.play(count):
            held = [name for bit, name in JOY_NAMES.items() if move.joystick & bit]
            if not move.lost:
                moves["+".join(held) or "none"][move.columns, move.rows] += 1
            done.update(session.byte(dubcrt.PICKUPS) - done.n)
    return dict(moves)


def game(crt: bytes) -> dict[str, Counter]:
    """Play for as many pickups as the puzzle needs."""
    session = Dubcrt(crt)
    session.boot()
    session.launch(GAME)
    moves = played(session, session.pickups_needed())
    for name, steps in moves.items():
        counts = ", ".join(f"{step} x{n}" for step, n in steps.most_common())
        print(f"{name:12}(columns, rows): {counts}")
    return moves


def puzzle(crt: bytes) -> Dubcrt:
    """Unlock and start the remix tool from power-on with keys and joystick only."""
    session = Dubcrt(crt)

    def report(event: str) -> None:
        print(
            f"{session.clock.monotonic():6.1f}s {event}: gate {session.gate}, tiles "
            f"{session.grid.hex(' ')} turn through 1-{session.byte(dubcrt.ROTATIONS) - 1}"
        )

    session.boot()
    report("title")
    session.launch(GAME)
    played(session, session.pickups_needed())
    session.leave()
    report("game played")
    for number in range(len(STAGES)):
        target = session.stage(number)
        turns = sum(session.rotations(target).values())
        with tqdm(total=turns, unit="turn") as done:
            session.turn(target, done.update)
        report(f"stage {number + 1}")
    session.launch(REMIX)
    report("key 9")
    return session


def gates(crt: bytes) -> dict[str, dict[int, set[str]]]:
    """``{variable: {pc: listings}}``: every instruction that stores to one."""
    stores = {variable: defaultdict(set) for variable in GATES}
    for name, listing in tqdm(listings(crt, 1), total=len(NAMES) + 1, unit="listing"):
        for xref in xrefs(listing):
            for variable, address in GATES.items():
                if xref.addr == address and xref.kind in ("write", "rmw"):
                    stores[variable][xref.pc].add(name)
    for variable, found in stores.items():
        print(f"{variable} ${GATES[variable]:04X}")
        for pc, names in sorted(found.items()):
            print(f"  ${pc:04X} in {', '.join(sorted(names))}")
    return stores


PROBES = {probe.__name__: probe for probe in (controls, tunes, game, puzzle, gates)}


def main(argv: list[str] | None = None) -> None:
    """Command line entry point."""
    parser = cli.parser(__doc__)
    parser.add_argument("probe", choices=PROBES)
    args = parser.parse_args(argv)
    PROBES[args.probe](args.crt.read_bytes())


if __name__ == "__main__":
    main()
