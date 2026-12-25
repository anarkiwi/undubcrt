"""Operating the synthetic cartridge."""

import numpy as np
import pytest
from vagrant_moses.inputs import JOY_FIRE, JOY_LEFT, JOY_RIGHT, JOY_UP

import cartridge
from tools import dubcrt
from tools.dubcrt import FRAME, GAME, PLAYER, REMIX, TITLE


def test_boot_waits_for_the_key_scan(title):
    assert title.app == TITLE
    assert title.peek(dubcrt.LIMITS, 8) == bytes(cartridge.LIMITS)
    assert title.log.executed.sum() == 0
    title.run_cycles(FRAME)
    assert title.byte(dubcrt.FIRST_BOOT) == 0


def test_a_clone_is_independent_and_runs_identically(title):
    twin = title.clone()
    for session in (title, twin):
        with session.held("F1"):
            session.run_cycles(10 * FRAME)
    assert title.peek(0, 0x10000) == twin.peek(0, 0x10000)
    twin.poke(dubcrt.GRID, b"\x09")
    assert title.byte(dubcrt.GRID) != 9
    ran = title.log.executed.copy()
    twin.launch(3)
    assert np.array_equal(title.log.executed, ran) and title.app != twin.app


@pytest.mark.parametrize("app", range(REMIX))
def test_launch_and_leave(title, app):
    title.launch(app)
    assert title.app == app
    title.leave()
    assert title.app == TITLE


def test_leaving_the_title_does_nothing(title):
    before = title.m.cycle
    title.leave()
    assert title.m.cycle == before


def test_the_remix_tool_needs_the_puzzle(title):
    with pytest.raises(TimeoutError, match="9 ends the app"):
        title.launch(REMIX)
    title.poke(dubcrt.GATE, b"\x02")
    title.launch(REMIX)


def test_an_unexpected_app_is_an_error(title, monkeypatch):
    monkeypatch.setattr(title, "switch", lambda key: 3)
    with pytest.raises(RuntimeError, match="key 1 started app 3"):
        title.launch(0)
    title.poke(dubcrt.APP, b"\x03")
    with pytest.raises(RuntimeError, match="SPACE started app 3"):
        title.leave()


def test_cycle_param_covers_every_value(title):
    for param, limit in enumerate((*cartridge.LIMITS, 7)):
        values = title.cycle_param(param)
        first = (*cartridge.VALUES, 0)[param]
        assert values == [(first + i) % (limit + 1) for i in range(limit + 1)]


def test_choose_tune(title):
    title.poke(dubcrt.GATE, b"\x01")
    title.choose_tune(5)
    title.launch(2)
    assert title.byte(dubcrt.LOADED_TUNE) == 5


def test_moves_follow_the_joystick(title):
    title.launch(GAME)
    title.start_game()
    steps = []
    for joystick in (JOY_LEFT, JOY_RIGHT, JOY_FIRE, JOY_UP):
        before = title.byte(PLAYER[0])
        title.move(joystick)
        steps.append(title.byte(PLAYER[0]) - before)
    assert steps == [-1, 1, 0, 0]


def test_play_loses_lives_only_without_a_pickup_in_reach(title):
    title.launch(GAME)
    moves = list(title.play(2))
    first, second = cartridge.PICKUP_COLUMNS
    assert sum(move.lost for move in moves) == 2
    assert title.byte(dubcrt.PICKUPS) == 2
    after = max(i for i, move in enumerate(moves) if move.lost) + 1
    assert [m.columns for m in moves[after:]] == [1] * (second - cartridge.START_COLUMN)
    assert title.byte(PLAYER[0]) == second > first


def test_turn_refuses_rotations_out_of_reach(title):
    with pytest.raises(ValueError, match="only turn through 1-2"):
        title.turn(title.stage(1))


def test_the_puzzle_opens_the_gate_a_stage_at_a_time(title):
    title.poke(dubcrt.PICKUPS, bytes([title.pickups_needed()]))
    title.launch(0)
    title.leave()
    assert title.byte(dubcrt.ROTATIONS) == dubcrt.ALL_ROTATIONS
    assert title.pickups_needed() == 0
    for number, target in enumerate(cartridge.STAGES):
        turns = []
        title.turn(title.stage(number), turns.append)
        assert title.gate == number + 1
        assert title.grid[:4] + title.grid[5:] == target[:4] + target[5:]
    # Two tiles differ between the stages, by two rotations each.
    assert turns == [1] * 4
