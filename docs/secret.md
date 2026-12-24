# Unlocking the remix tool

The title screen is a 3×3 pipe puzzle. Solving it opens the hidden **defMON** remix tool
on key **9**. `python -m tools.probe puzzle` goes through every step below with keys and
joystick only, and `python -m tools.capture` takes the pictures on the way.

## Walkthrough

### 1. Collect `$` pickups in the game

Press **8**, press fire to start, collect `$` pickups, then press **SPACE** to return to
the title. Until you have done so, the title's tiles only alternate between two rotations.
All of the rotations take 36 pickups; the first stage's tiles need 20 and the second's all
36. They may be collected over several visits to the game: every four brought back to the
title free one more rotation, and a remainder below four is lost.

![the game](../img/02_game.png)

### 2. Rotate the tiles

Eight number keys each rotate one tile. The centre tile sets itself.

```
        ┌─────┬─────┬─────┐
        │  1  │  2  │  3  │
        ├─────┼─────┼─────┤
        │  4  │  ·  │  5  │
        ├─────┼─────┼─────┤
        │  6  │  7  │  8  │
        └─────┴─────┴─────┘
```

A key rotates its tile one step and also starts that key's app, so press **SPACE** to
return to the title after each.

![scrambled puzzle](../img/03_scrambled.png)

### 3. Solve stage 1

Rotate the tiles until they form the ring below. The lines behind them turn blue. From now
on **C=** on the title picks the tune that the next app plays.

![stage 1 solved](../img/04_stage1.png)

### 4. Solve stage 2

Only the four edge tiles, keys **2**, **4**, **5** and **7**, still need rotating. When
the network closes, the lines turn red and the credits scroll past.

![stage 2 solved](../img/05_reveal.png)

### 5. Press 9

The remix tool starts. Its [parameter keys](controls.md) change the sound of its three
channels as it plays.

![the remix tool](../img/06_secret.png)

## How it works

| Address | Role | Stored to by |
|---------|------|--------------|
| `$0FFB` | pickups held | `$C02B` in the game's init clears it, `$C604` counts a pickup, `$C092` in the title spends one |
| `$0FFD` | rotation range | `$0839` sets 3 at boot, `$C0A4` in the title raises it |
| `$0FFE` | stages solved | `$0834` clears it at boot, `$C102` and `$C11B` in the title set 1 and 2 |
| `$0FF0`–`$0FF8` | the tiles, by row | the key scan, and the title for the centre tile |

`python -m tools.probe gates` finds these stores in the disassembly of every app.

**Rotations.** A number key increments its tile, which wraps to 1 on reaching `$0FFD`, so
keyed tiles take the values 1 to `$0FFD` − 1: 1–2 at boot. Each time the title starts it
spends all pickups held, and every fourth raises `$0FFD` by one, until it is 12. The count
towards the next four (`$C24D`) is part of the title's code and is unpacked afresh with it.
The game clears the pickups when it starts, so only those brought to the title count.

**Stages.** The title compares the tiles with two targets in turn:

| Stage | Tiles | Effect |
|-------|-------|--------|
| 1 | `07 02 04 / 01 00 01 / 06 02 05` | `$0FFE` becomes 1 and the centre tile `03` |
| 2 | `07 0b 04 / 09 03 08 / 06 0a 05` | `$0FFE` becomes 2 |

Key **9** does nothing on the title until `$0FFE` is 2.

**No other way in.** Those are the only stores to these variables. `$0FFB` is part of the
image unpacked at boot, as `$00`, so it does not depend on what RAM holds at power-on.

**The first pass.** The dispatcher treats `$0CAE` = 1 as its first pass: it skips clearing
the display and runs the boot animation as app 9. The flag is unpacked as 1 and cleared at
`$08F1` once the animation has started, so it is not a way to the remix tool.
