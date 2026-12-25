"""The command line tools on the synthetic cartridge."""

import numpy as np
import pytest
from jennings.acme import assemble
from PIL import Image

import cartridge
from tools import banks, capture, compare, debug, disasm, dubcrt, dump, probe
from tools.dubcrt import CODE_AREAS, NAMES

DISPATCH = 0x0852


def test_banks(crt_path, tmp_path):
    banks.main(["--crt", str(crt_path), "--out", str(tmp_path)])
    files = sorted(tmp_path.iterdir())
    assert [path.name for path in files] == [f"bank{i}.bin" for i in range(4)]
    assert tuple(path.read_bytes() for path in files) == cartridge.banks()


@pytest.fixture(name="dumps", scope="module")
def _dumps(crt_path, tmp_path_factory):
    out = tmp_path_factory.mktemp("ram")
    dump.main(["--crt", str(crt_path), "--out", str(out), "--seconds", "0.5"])
    return out


def compared(crt_path, *args):
    return compare.main(["--crt", str(crt_path), "--seconds", "0.5", *map(str, args)])


def test_dumps_are_of_each_app(dumps):
    states = {name: (dumps / f"{name}.bin").read_bytes() for name in NAMES}
    assert [data[dubcrt.APP] for data in states.values()] == [9, *range(9)]
    assert states["app8"][dubcrt.GATE] == 2


def test_a_dump_matches_its_own_app(crt_path, dumps, capsys):
    assert compared(crt_path, *(dumps / f"{name}.bin" for name in NAMES)) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == len(NAMES)
    assert all("differing code 0/" in line for line in lines)


@pytest.mark.parametrize(
    "name, address, cause, status",
    [
        ("title", DISPATCH, "code", 1),
        ("title", dubcrt.KEY_CELLS, "unpacked", 1),
        ("title", 0xD020, "io", 0),
        ("title", 0x7000, "power-on", 0),
        # The key that starts app 0 turns the first tile.
        ("app0", dubcrt.GRID, "written", 0),
    ],
)
def test_a_difference_is_put_down_to_its_cause(
    crt_path, dumps, tmp_path, capsys, name, address, cause, status
):
    data = bytearray((dumps / f"{name}.bin").read_bytes())
    data[address] ^= 0xFF
    path = tmp_path / "changed.bin"
    path.write_bytes(data)
    assert compared(crt_path, path) == status
    counts = capsys.readouterr().out.split("differing ")[1].splitlines()[0]
    differing = [c.split("/")[0] for c in counts.split(", ")]
    assert [c for c in differing if not c.endswith(" 0")] == [f"{cause} 1"]


def test_compare_reaches_apps_with_the_gate_poked_open(crt_path, tmp_path, capsys):
    session = dubcrt.Dubcrt(crt_path.read_bytes())
    twin = next(s for name, s in dubcrt.unlocked(session) if name == "app8")
    twin.clock.sleep(0.5)
    path = tmp_path / "remix.bin"
    path.write_bytes(twin.mem_get(0, 0xFFFF))
    assert compared(crt_path, "--unlocked", path) == 0
    assert "remix.bin app8: differing code 0/" in capsys.readouterr().out


def test_compare_rejects_other_files(crt_path, capsys):
    with pytest.raises(SystemExit):
        compared(crt_path, crt_path.parent / "synthetic.crt")
    assert "is not a 64K dump" in capsys.readouterr().err


def test_boot_copy_is_the_stub(crt_path):
    copy = disasm.boot_copy(crt_path.read_bytes())
    bank = cartridge.banks()[0]
    stub = bank[copy.src - disasm.ROML :][: copy.n]
    assert copy.dst == 0x0100
    # From LDA #1 to the copy loop's RTS.
    assert stub[:2] == b"\xa9\x01" and stub[-1] == 0x60


def test_listings_assemble_to_what_they_list(crt_path, tmp_path):
    names = ("bank0", "title", "app7")
    main = ["--crt", str(crt_path), "--out", str(tmp_path), "--seconds", "0.5"]
    disasm.main([*main, *names])
    assert {path.stem for path in tmp_path.iterdir()} == set(names)
    made = {n: assemble((tmp_path / f"{n}.asm").read_text())[0] for n in names}
    assert made["bank0"] == cartridge.banks()[0]
    session = dubcrt.Dubcrt(crt_path.read_bytes())
    apps = dict(dubcrt.unlocked(session))
    low, high = CODE_AREAS[1]
    for name in names[1:]:
        code = apps[name].peek(low, 0x20)
        assert made[name][-(high - low) :][:0x20] == code


def test_disasm_rejects_unknown_names(crt_path, capsys):
    with pytest.raises(SystemExit):
        disasm.main(["--crt", str(crt_path), "app9"])
    assert "no such listing: app9" in capsys.readouterr().err


def test_capture(crt_path, tmp_path):
    capture.main(["--crt", str(crt_path), "--out", str(tmp_path)])
    assert [path.stem for path in sorted(tmp_path.iterdir())] == capture.SHOTS
    grabs = []
    for path in sorted(tmp_path.iterdir()):
        with Image.open(path) as image:
            grabs.append(np.asarray(image.convert("RGB")))
    # Only the reveal shows the credit, on the second text row.
    differs = np.flatnonzero((grabs[0] != grabs[4]).any((1, 2)))
    assert 8 <= differs.min() and differs.max() < 16


@pytest.fixture(name="run_probe")
def _run_probe(crt_path, capsys):
    def run(name):
        probe.main([name, "--crt", str(crt_path)])
        return capsys.readouterr().out

    return run


def test_probe_controls(run_probe):
    rows = [line.split() for line in run_probe("controls").splitlines()]
    counts = [str(limit + 1) for limit in cartridge.LIMITS]
    tunes = ["8"] * 8 + ["10"]
    assert rows[1:] == [
        [f"app{i}", str(i + 1), *counts, tunes[i]] for i in range(len(tunes))
    ]


@pytest.mark.parametrize("cartridge_path", ["crt_path", "real_crt"])
def test_probe_tunes(request, cartridge_path):
    crt_path = request.getfixturevalue(cartridge_path)
    assert probe.tunes(crt_path.read_bytes()) == {
        0: [0] * 8,
        1: list(range(9)),
        2: list(range(10)),
    }


def test_probe_game(crt_path):
    moves = probe.game(crt_path.read_bytes())
    assert moves["left"].keys() == {(-1, 0)}
    assert moves["right"].keys() == {(1, 0)}


def test_probe_puzzle(run_probe):
    lines = run_probe("puzzle").splitlines()
    events = [line.split("s ", 1)[1].split(",")[0] for line in lines]
    assert events == [
        "title: gate 0",
        "game played: gate 0",
        "stage 1: gate 1",
        "stage 2: gate 2",
        "key 9: gate 2",
    ]


def test_probe_gates(crt_path):
    stores = probe.gates(crt_path.read_bytes())
    counts = {name: [sorted(n) for n in at.values()] for name, at in stores.items()}
    assert counts["first boot"] == [sorted(NAMES)]
    assert sorted(counts["pickups"]) == [["app7"], ["app7"], ["title"]]
    assert counts["rotations"] == [["title"]]
    assert counts["gate"] == [["title"], ["title"]]


def test_debug_opens_an_app_by_name(crt_path, capsys):
    commands = "print cpu(@app); print cpu(@gate); break app_irq; run; back"
    assert debug.main(["--crt", str(crt_path), "app8", "--do", commands]) == 0
    out = capsys.readouterr().out
    assert "\n8 $8\n" in out and "\n2 $2\n" in out
    assert "break $C003" in out and "app_irq:" in out
