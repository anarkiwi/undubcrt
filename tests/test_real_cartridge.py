"""The findings in docs/, on the real cartridge."""

import pytest

from tools import dubcrt, probe
from tools.dubcrt import FRAME, GAME, REMIX, STAGES, TITLE, Dubcrt

TARGETS = "070204010001060205", "070b04090308060a05"


@pytest.fixture(name="crt", scope="module")
def _crt(real_crt):
    return real_crt.read_bytes()


@pytest.fixture(name="at_title", scope="module")
def _at_title(crt):
    session = Dubcrt(crt)
    session.boot()
    session.run_cycles(FRAME)
    return session


def test_boot_state(at_title):
    assert at_title.app == TITLE and at_title.gate == 0
    assert at_title.byte(dubcrt.ROTATIONS) == 3
    assert at_title.byte(dubcrt.PICKUPS) == at_title.byte(dubcrt.FIRST_BOOT) == 0
    assert tuple(at_title.stage(i).hex() for i in range(len(STAGES))) == TARGETS


@pytest.mark.parametrize("app", range(REMIX))
def test_keys_launch_apps_and_space_returns(at_title, app):
    session = at_title.clone()
    session.launch(app)
    session.leave()


def test_puzzle_by_input_alone(crt):
    session = probe.puzzle(crt)
    assert session.app == REMIX and session.gate == 2
    assert session.grid.hex() == TARGETS[1]


def test_key_9_is_locked(at_title):
    session = at_title.clone()
    session.poke(dubcrt.GATE, b"\x01")
    with pytest.raises(TimeoutError):
        session.switch("9")


def test_four_pickups_free_one_rotation(at_title):
    for pickups, rotations in ((3, 3), (4, 4), (8, 5), (36, 12), (40, 12)):
        session = at_title.clone()
        session.launch(0)
        session.poke(dubcrt.PICKUPS, bytes([pickups]))
        session.leave()
        assert session.byte(dubcrt.ROTATIONS) == rotations
        assert session.byte(dubcrt.PICKUPS) == max(0, pickups - 36)


def test_the_game_clears_the_pickups(at_title):
    session = at_title.clone()
    session.poke(dubcrt.PICKUPS, b"\x05")
    session.launch(GAME)
    assert session.byte(dubcrt.PICKUPS) == 0
