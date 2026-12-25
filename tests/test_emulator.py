"""What a session records, and how it waits."""

import numpy as np
import pytest
from jennings.acme import assemble
from PIL import Image
from vagrant_moses.cartridge import MAGIC_DESK, Cartridge, Chip, write_crt

from cartridge import HEADER
from tools.dubcrt import APP, GRID, PARAMS, SCREEN
from tools.emulator import FRAME, HZ, PALETTE, Session

LOOP = """
%s
    sei
    ldx #loop_end - loop_start - 1
-   lda loop_load, x
    sta $2000, x
    dex
    bpl -
    jmp $2000
loop_load
!pseudopc $2000 {
loop_start
    lda #7
    sta $3000
    sta $d020
-   lda $3001
    beq -
    !byte $02
loop_end
}
* = $9fff
    !byte 0
"""


@pytest.fixture(name="loop")
def _loop():
    chip = Chip(0, 0, 0x8000, assemble(LOOP % HEADER)[0])
    crt = write_crt(Cartridge(MAGIC_DESK, 0, 1, "LOOP", (chip,)))
    session = Session(crt, trace=True)
    session.until(lambda: session.peek(0x3000) == b"\x07", 1, "store")
    return session


def test_executed_marks_only_instructions_fetched_from_ram(loop):
    loop.run(FRAME)
    starts = [0x2000, 0x2002, 0x2005, 0x2008, 0x200B]
    assert np.flatnonzero(loop.executed).tolist() == starts


def test_writer_is_the_last_store_to_ram(loop):
    assert loop.writer[0x3000] == 0x2002
    assert loop.writer[0xD020] == -1
    assert 0x8000 <= loop.writer[0x2000] < 0xA000


def test_a_fork_records_its_own_stores(loop):
    twin = loop.fork()
    twin.writer[:] = -1
    twin.poke(0x2006, b"\x02\x30")
    twin.machine.mpu.pc = 0x2000
    twin.run(FRAME)
    assert twin.writer[0x3002] == 0x2005 and loop.writer[0x3002] == -1


def test_a_jammed_cpu_raises(loop):
    loop.poke(0x3001, b"\x01")
    with pytest.raises(RuntimeError, match="JAM at"):
        loop.run(FRAME)


def test_until_gives_up_on_emulated_time(loop):
    began = loop.monotonic()
    with pytest.raises(TimeoutError, match="never: not after 0.5"):
        loop.until(lambda: False, 0.5, "never")
    assert 0.5 <= loop.monotonic() - began < 0.5 + 2 * FRAME / HZ


def test_a_fork_is_independent_and_runs_identically(title):
    twin = title.fork()
    for session in (title, twin):
        with session.held("F1"):
            session.run(10 * FRAME)
    assert title.peek(0, 0x10000) == twin.peek(0, 0x10000)
    twin.poke(GRID, b"\x09")
    assert title.peek(GRID) != b"\x09"
    ran = title.executed.copy()
    twin.launch(3)
    assert np.array_equal(title.executed, ran) and title.app != twin.app


def test_a_key_is_released_after_its_block(title):
    with title.held("F1"):
        title.until(lambda: title.peek(PARAMS) == b"\x02", 1, "F1")
    title.sleep(1)
    assert title.peek(PARAMS) == b"\x02"


def test_screengrab_draws_the_active_window(title, tmp_path):
    title.poke(SCREEN, bytes(1000))
    title.poke(SCREEN + 41, b"\xa0")
    title.screengrab(tmp_path / "grab.png")
    with Image.open(tmp_path / "grab.png") as image:
        assert image.size == (320, 200)
        pixels = np.asarray(image.convert("RGB"))
    cell = pixels[8:16, 8:16]
    assert (cell == PALETTE[1]).all()
    assert title.peek(APP) == b"\x09"
