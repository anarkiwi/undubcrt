"""The findings in docs/, on the real cartridge."""

import hashlib

import pytest

from tools import banks, dubcrt, probe
from tools.dubcrt import GAME, REMIX, STAGES, TITLE, Dubcrt
from tools.emulator import FRAME

BANKS = (
    "4dc472ba6d7e3c40d85de803b239389aa429b0efdf25cb2b626d465ea5557ef1",
    "25228c45de5857e1acad2931d729d87265f4617d8931db6a0a48a3771254ce07",
    "d2e52443d213f16993f7e0849c8f59b155dfc0c76e850f96b7c2879778a8fb26",
    "e3206d29a466dfbded9a3fac1a6a471cb57e8789a794ab2b1f671212f415350c",
)
TARGETS = "070204010001060205", "070b04090308060a05"


@pytest.fixture(name="crt", scope="module")
def _crt(real_crt):
    return real_crt.read_bytes()


@pytest.fixture(name="at_title", scope="module")
def _at_title(crt):
    session = Dubcrt(crt)
    session.boot()
    session.run(FRAME)
    return session


def test_banks(real_crt, tmp_path):
    banks.main(["--crt", str(real_crt), "--out", str(tmp_path)])
    files = [tmp_path / f"bank{i}.bin" for i in range(len(BANKS))]
    assert tuple(hashlib.sha256(f.read_bytes()).hexdigest() for f in files) == BANKS


def test_boot_state(at_title):
    assert at_title.app == TITLE and at_title.gate == 0
    assert at_title.byte(dubcrt.ROTATIONS) == 3
    assert at_title.byte(dubcrt.PICKUPS) == at_title.byte(dubcrt.FIRST_BOOT) == 0
    assert tuple(at_title.stage(i).hex() for i in range(len(STAGES))) == TARGETS


@pytest.mark.parametrize("app", range(REMIX))
def test_keys_launch_apps_and_space_returns(at_title, app):
    session = at_title.fork()
    session.launch(app)
    session.leave()


def test_puzzle_by_input_alone(crt):
    session = probe.puzzle(crt)
    assert session.app == REMIX and session.gate == 2
    assert session.grid.hex() == TARGETS[1]


def test_key_9_is_locked(at_title):
    session = at_title.fork()
    session.poke(dubcrt.GATE, b"\x01")
    with pytest.raises(TimeoutError):
        session.switch("9")


def test_four_pickups_free_one_rotation(at_title):
    for pickups, rotations in ((3, 3), (4, 4), (8, 5), (36, 12), (40, 12)):
        session = at_title.fork()
        session.launch(0)
        session.poke(dubcrt.PICKUPS, bytes([pickups]))
        session.leave()
        assert session.byte(dubcrt.ROTATIONS) == rotations
        assert session.byte(dubcrt.PICKUPS) == max(0, pickups - 36)


def test_the_game_clears_the_pickups(at_title):
    session = at_title.fork()
    session.poke(dubcrt.PICKUPS, b"\x05")
    session.launch(GAME)
    assert session.byte(dubcrt.PICKUPS) == 0
