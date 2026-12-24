"""A Magic Desk cartridge with dubcrt.crt's memory map and none of its code or data.

The tools operate it as they do the real one: it boots through a copied stub, runs the
title and nine apps from a resident dispatcher, and has a small game and puzzle."""

from functools import cache

from jennings.acme import Acme
from vagrant_moses.cartridge import MAGIC_DESK, Cartridge, Chip, write_crt
from vice_driver.keys import lookup

from tools.capture import CREDIT
from tools.dubcrt import PARAM_KEYS

SWITCH_KEYS = (*"123456789", "SPACE")
LIMITS = (3, 0, 1, 7, 2, 2, 5, 1)
VALUES = (1, 0, 0, 0, 0, 0, 0, 0)
STAGES = bytes((2, 3, 1, 1, 0, 1, 1, 2, 1)), bytes((2, 5, 1, 3, 3, 1, 1, 2, 1))
START_COLUMN, PICKUP_COLUMNS = 3, (6, 9)
LADDER_COLUMN = 7
WALL_COLUMN = 12

# The head of a cartridge at $8000, which the KERNAL starts at ``cold``.
HEADER = """
* = $8000
    !word cold, cold
    !byte $c3, $c2, $cd, $38, $30
cold"""

BANK0 = HEADER + """
    sei
    ldx #stub_end - stub_start - 1
-   lda stub_load, x
    sta $0100, x
    dex
    bpl -
    jmp $0100
stub_load
!pseudopc $0100 {
stub_start
    lda #1
    ldy #$08
    jsr copy_bank
    lda #2
    ldy #$40
    jsr copy_bank
    jmp $0801
copy_bank
    sta $de00
    sty copy_to + 2
    lda #$80
    sta copy_from + 2
    ldy #$20
    ldx #0
copy_from
    lda $8000, x
copy_to
    sta $0800, x
    inx
    bne copy_from
    inc copy_from + 2
    inc copy_to + 2
    dey
    bne copy_from
    rts
stub_end
}
* = $9fff
    !byte 0
"""

RESIDENT = """
tune = $0bf1
app = $0bf2
first_boot = $0cae
limits = $0fd0
params = $0fe0
grid = $0ff0
gate = $0ffe
state = $0fff
* = $0800
    !byte 0
    sei
    lda #$7f
    sta $dc0d
    sta $dd0d
    lda $dc0d
    lda $dd0d
    lda #$35
    sta $01
    lda #$ff
    sta $dc02
    lda #<irq
    sta $fffe
    lda #>irq
    sta $ffff
    lda #$1b
    sta $d011
    lda #0
    sta $d012
    lda #1
    sta $d01a
    cli
    jmp dispatch
* = $0852
dispatch
    lda first_boot
    beq +
    lda #$be
    sta limits
    lda #$ef
    sta limits + 1
    lda #1
    sta state
+   jsr pause
    ldx app
    lda gate
    beq +
    cpx #9
    beq +
    lda params + 8
    sta tune
+
    lda images, x
    ldy image_pages, x
    jsr unpack
    ldx #7
-   lda $c009, x
    sta params, x
    lda $c019, x
    sta limits, x
    dex
    bpl -
    ldy app
    cpy #7
    bcc +
    lda tune
    sta params + 8
+   lda tune
    jsr $1000
    jsr $c000
    lda #1
    sta state
    lda #0
    sta first_boot
-   jsr $c006
    lda state
    cmp #2
    bne -
    jmp dispatch
pause
    ldx #5
--
-   lda $d011
    bpl -
-   lda $d011
    bmi -
    dex
    bne --
    rts
irq
    pha
    txa
    pha
    tya
    pha
    lda state
    cmp #1
    bne done
    lda limits
    cmp #$be
    beq done
    jsr $1003
    jsr $c003
    jsr scan
done
    lda #$ff
    sta $d019
    pla
    tay
    pla
    tax
    pla
    rti
scan
    ldx gate
    lda tunes, x
    sta limits + 8
    inc frames
    lda frames
    and #3
    bne switches
    ldx #8
-   lda param_rows, x
    sta $dc00
    lda $dc01
    and param_columns, x
    bne ++
    inc params, x
    lda limits, x
    cmp params, x
    bcs ++
    lda #0
    sta params, x
++  dex
    bpl -
switches
    ldx #9
-   lda switch_rows, x
    sta $dc00
    lda $dc01
    and switch_columns, x
    bne ++
    jsr switch
++  dex
    bpl -
    lda #$ff
    sta $dc00
    rts
switch
    ldy app
    cpy #9
    beq from_title
    cpx #9
    bne +
    beq go
from_title
    cpx #9
    beq +
    cpx #8
    bne turn
    ldy gate
    cpy #2
    bne +
go
    stx app
    lda #2
    sta state
+   rts
turn
    ldy cells, x
    lda grid, y
    clc
    adc #1
    cmp $0ffd
    bne +
    lda #1
+   sta grid, y
    jmp go
frames
    !byte 0
tunes
    !byte 7, 8, 9
images
    !byte $44, $44, $44, $44, $44, $44, $44, $48, $44, $40
image_pages
    !byte 1, 1, 1, 1, 1, 1, 1, 9, 1, 4
%(key_tables)s
* = $0bf1
    !byte 0, 9, 1
* = first_boot
    !byte 1
* = $0cd3
cells
    !byte 0, 1, 2, 3, 5, 6, 7, 8
* = $0e00
unpack
    sta from + 2
    lda #$c0
    sta to + 2
    ldx #0
from
    lda $4000, x
to
    sta $c000, x
    inx
    bne from
    inc from + 2
    inc to + 2
    dey
    bne from
    rts
* = grid
    !byte 1, 2, 1, 1, 0, 1, 1, 2, 1
* = $0ffb
    !byte 0, 0, 3, 0, 0
* = $1000
    jmp +
    jmp +
    jmp +
+   rts
* = $27ff
    !byte 0
"""

APPS = """
!macro header .init, .irq, .main {
    jmp .init
    jmp .irq
    jmp .main
    !byte %(values)s
    !fill 8, 1
    !byte %(limits)s
    !fill 8, 1
}
* = $4000
!pseudopc $c000 {
    +header title_init, idle, idle
stage1
    !byte %(stage1)s
stage2
    !byte %(stage2)s
title_init
    ldx #0
-   lda #$64
    sta $0400, x
    sta $0500, x
    sta $0600, x
    sta $06e8, x
    lda #1
    sta $d800, x
    sta $d900, x
    sta $da00, x
    sta $dae8, x
    inx
    bne -
    lda #$15
    sta $d018
shuffle
    lda $0ffb
    beq match
    lda $0ffd
    cmp #12
    beq match
    dec $0ffb
    inc spent
    lda spent
    and #3
    sta spent
    bne shuffle
    inc $0ffd
    jmp shuffle
match
    lda $0ffe
    bne second
    ldx #8
-   lda $0ff0, x
    cmp stage1, x
    bne idle
    dex
    bpl -
    lda #3
    sta $0ff4
    inc $0ffe
second
    ldx #8
-   lda $0ff0, x
    cmp stage2, x
    bne idle
    dex
    bpl -
    lda #2
    sta $0ffe
    ldx #credit_end - credit - 1
-   lda credit, x
    sta $0428, x
    dex
    bpl -
idle
    rts
credit
    !byte %(credit)s
credit_end
!fill $c24d - *, 0
spent
    !byte 0
}
* = $4400
!pseudopc $c000 {
    +header app_init, app_irq, app_idle
app_init
    ldx app
    stx $0400
app_idle
    rts
app_irq
    inc ticks
    rts
ticks
    !byte 0
app = $0bf2
}
* = $4800
!pseudopc $c000 {
    +header game_init, game_irq, game_idle
game_init
    lda #0
    sta $0ffb
game_idle
    rts
game_irq
    lda map
    bne playing
    ldx #0
    lda #$20
-   sta $0400, x
    inx
    bne -
    ldx round
    lda pickups, x
    sta pickup
    tax
    lda #$24
    sta $0400, x
    lda #2
    sta map
playing
    lda lives
    bmi over
    ldx #2
    jmp move_actor
over
    lda $dc00
    and #$10
    bne +
    lda #1
    sta lives
    rts
+   dec wait
    bne +
    lda #10
    sta wait
    lda #0
    sta map
    lda #1
    sta round
+   rts
round
    !byte 0
wait
    !byte 10
pickup
    !byte 0
pickups
    !byte $ff, %(first)d
!fill $c385 - *, 0
map
    !byte 0
!fill $c426 - *, 0
lives
    !byte $ff
!fill $c429 - *, 0
move_actor
    dec timers, x
    bpl moved
    lda periods, x
    sta timers, x
    lda jump
    beq grounded
    dec jump
    inc rows, x
    rts
grounded
    lda $dc00
    lsr
    bcs +
    ldy columns, x
    cpy #%(ladder)d
    bne +
    dec rows, x
+   lsr
    bcs +
    ldy columns, x
    cpy #%(ladder)d
    bne +
    inc rows, x
+   lsr
    bcs +
    dec columns, x
+   lsr
    bcs +
    ldy columns, x
    cpy #%(wall)d
    beq +
    inc columns, x
+   lsr
    bcs +
    inc jump
    dec rows, x
+   lda columns, x
    beq lose
    cmp pickup
    bne moved
    tay
    lda #$20
    sta $0400, y
    inc $0ffb
    tya
    eor #%(swap)d
    sta pickup
    tay
    lda #$24
    sta $0400, y
moved
    rts
lose
    dec lives
    lda #%(start)d
    sta columns, x
    rts
!fill $c6fa - *, 0
jump
    !byte 0, 0, 0, 0, 0
!fill $c863 - *, 0
columns
    !byte 0, 0, %(start)d
!fill $c86b - *, 0
rows
    !byte 0, 0, 12
!fill $c88b - *, 0
timers
    !byte 0, 0, 0
!fill $c893 - *, 0
periods
    !byte 0, 0, 1
}
* = $5fff
    !byte 0
"""


def _bytes(values):
    return ", ".join(str(value) for value in values)


def _key_tables():
    tables = []
    for name, keys in (("switch", SWITCH_KEYS), ("param", PARAM_KEYS)):
        rows, columns = zip(*map(lookup, keys))
        tables += [
            f"{name}_rows\n    !byte {_bytes(0xFF ^ 1 << row for row in rows)}",
            f"{name}_columns\n    !byte {_bytes(1 << column for column in columns)}",
        ]
    return "\n".join(tables)


def assemble(source):
    """The bytes ACME ``source`` assembles to."""
    return bytes(Acme([("cartridge.asm", source)]).run().output())


@cache
def banks():
    """The cartridge's four 8K banks."""
    first, second = PICKUP_COLUMNS
    apps = APPS % {
        "values": _bytes(VALUES),
        "limits": _bytes(LIMITS),
        "stage1": _bytes(STAGES[0]),
        "stage2": _bytes(STAGES[1]),
        "credit": _bytes(ord(char) & 0x3F for char in CREDIT),
        "first": first,
        "swap": first ^ second,
        "start": START_COLUMN,
        "ladder": LADDER_COLUMN,
        "wall": WALL_COLUMN,
    }
    resident = RESIDENT % {"key_tables": _key_tables()}
    return (*map(assemble, (BANK0, resident, apps)), bytes(0x2000))


@cache
def image():
    """The cartridge as a CRT image."""
    chips = tuple(Chip(0, bank, 0x8000, data) for bank, data in enumerate(banks()))
    return write_crt(Cartridge(MAGIC_DESK, 0, 1, "SYNTHETIC", chips))
