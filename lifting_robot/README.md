# Lifting robot (second design, not built yet)

Two arms that **pick chess pieces up** and set them down. It is a separate design from the sliding robot in the rest of this repository.

![Both arms over the board, from four sides](images/robot.png)

| | Sliding robot (rest of the repository) | Lifting robot (this folder) |
|---|---|---|
| Moves a piece | Slides it with a magnet | Grips its knob and lifts it |
| Squares | 50 mm | 35 mm |
| Control software | `chess_robot/` and `firmware/` | [`python -m lifting_robot`](software.md), plus a small button board |
| Parts and guides | `cad/` and `docs/` | This folder |

Do not mix parts, wiring or software between the two.

## Status

- **Nothing has been printed or built.** It has only been checked in CAD and simulation.
- Its [control software](software.md) has only run on simulated servos. `chess_robot` cannot drive these arms.
- In simulation both arms reach all 64 squares and the 16 tray places. The open fingers keep about 2.9 mm from neighbouring pieces, and 1 mm inside their cover.
- Estimated sag: the upper arm 0.4 mm and the forearm 0.3 mm under their own load after ten years, against a 1 mm limit.
- Not confirmed: some [servo sizes](hardware.md#sizes-the-design-uses), cable lengths, and the wiring.
- Joint limits, which the software keeps: shoulder -52 to 115 degrees, elbow 0 to 150 degrees, lift 0 to 55 mm, grip 0 to 24 degrees. Past them an arm meets its own cable or gear cover.

Have someone qualified check the design and the wiring before you use it.

## How it works

Each arm swings flat on two bearings at the shoulder and two at the elbow (195 mm + 195 mm), so the motors never hold the arm's weight.
A small servo drives a rack on a printed slide to raise and lower the head. Another opens two geared fingers, which close under the same 10 mm knob on every piece.
A magnet in each piece and under each square pulls the piece toward the middle, with about 1 N (100 g). By calculation it should stop within about 1.5 mm of the center, from as far as 10 mm away.
A power switch cuts all power to the motors. Five buttons with lights run the game: set up, start, pause, reset and release.

![One arm with its cables and screws, from four sides](images/arm.png)

## Build it

1. [Hardware list](hardware.md): what to buy
2. [Print it](#print-it): plates and single parts
3. [Assembly](assembly.md): from the first test print to the power switch test
4. [Wiring](wiring.md): every wire, with the checks before first power
5. [Software](software.md): from the first servo to a game

## Print it

Start with `00_lift_slide_test`, which shows [which slide fits your printer](assembly.md#test-the-lift-slide).

`print/` holds 18 more plates for a 256 x 256 mm bed, one filament each, with walls, infill and supports already set.
They total about 3.4 kg of PETG. On a smaller bed, use the single parts in `stl/`, which lie the right way up. The upper arm is the longest: it is 253 mm long and fits a 220 mm bed when turned about 60 degrees.

| Plates | Filament |
|--------|----------|
| 01 to 04, board quarters | Dark brown |
| 05 and 06, light squares | Cream |
| 07 and 08, console and trays | Dark green |
| 09 to 11, first arm and console lid | Ivory |
| 12 and 13, hubs, fingers, gears, inlays and lift slides | Brass |
| 14 to 16, second arm | Red |
| 17, pieces | Ivory |
| 18, pieces | Red |

- Plates 17 and 18, the pieces, need a pause at 2.8 mm to [put the magnets in](assembly.md#print-the-magnets-into-the-pieces). The files don't have it.
- The board's letters and the trays' rings are the last two layers, from 12.0 mm up. Change filament there if you want them in a light color.
- If your slicer drops the settings, use 0.2 mm layers and at least 4 walls and 30 % infill for arm parts. The **upper arm needs 6 walls and 100 % infill**, or it sags too much. The hub needs 5 walls and 60 % infill, the fingers 60 %, the lift gears, rails, carriages, spacers and pieces 100 %. The driven finger, the elbow caps and the knights need supports.
- With `stl/`, print both arms from the same files. How many of each: 1 per arm unless listed here.

| File in `stl/` | Total |
|------|-------|
| `tile` | 32 |
| `tray` | 4 |
| `board_*`, `console`, `console_lid` | 1 each |
| Pieces, per color | `pawn` 8, `rook` `knight` `bishop` `queen` 2, `king` 1 |

## Change it

`source/robot.step` opens the whole robot in any CAD program.

`source/gen.py` generates every part as a Partdown file, for the 3D Builds artifact type on claude.ai, which made the files here. That tool is not included.
`python source/gen.py OUTPUT_FOLDER` writes to `OUTPUT_FOLDER/project`. Nothing rebuilds `stl/`, `print/` or `robot.step` automatically, so export them again after a change.
`source/clash.py` sweeps the arms through their travel and looks for collisions. It reads a mesh export from the same tool.
