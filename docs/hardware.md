# Hardware bring-up checklist

Nothing built yet? Start with the [parts list](parts_list.md) and the [assembly guide](assembly.md).

PC software is ready for mock and visual validation. Flash firmware only after planner tests are boringly reliable.

## Repository layout

| Path | Role |
|------|------|
| `firmware/esp32_gateway/` | USB serial ↔ ESP-NOW bridge |
| `firmware/esp32_arm_receiver/` | Per-arm motion executor (flash twice: WHITE / BLACK) |
| `firmware/robot_ids.h` | Shared ESP-NOW MACs (run `make firmware-sync` after editing) |
| `chess_robot/` | PC brain: chess, inventory, planning, kinematics, vision |

## Network topology

```
PC  --USB serial JSON-->  ESP32 Gateway  --ESP-NOW-->  WHITE arm ESP32
                                         --ESP-NOW-->  BLACK arm ESP32
```

- PC owns chess state, inventory, trajectories, and recovery policy.
- Gateway only routes packets; **DONE/FAULT come from the arm**, not radio ACK alone.
- Wire frames are newline-delimited JSON, max **240 bytes** (ESP-NOW payload budget).

## Before first power-on

1. Flash each board once and read its address from the serial monitor (115200 baud). Put the addresses in `firmware/robot_ids.h` (or `robot_ids.local.h`), run `make firmware-sync`, and flash again.
2. Flash `firmware/esp32_arm_receiver/` once with `#define ARM_ID "WHITE"`, once with `"BLACK"`. See [firmware/README.md](../firmware/README.md).
3. Confirm the three servo signal pins, e-stop, magnet driver, pickup sensor, and **servo-rail enable (GPIO 27)** match the sketch. **No homing switches** — MG995 servos are absolute-position, so there is no homing sweep. Servos stay detached until a confirmed `HOME`.
4. Calibrate the per-joint angle→microsecond map (`jointCal` `midUs` / `usPerDeg` / `dir` in the arm sketch) so a commanded logical joint angle lands on the true mechanical angle. The home pose in the sketch (`HOME_ANGLES`) must match `home_*` in `chess_robot/config.py`.
5. Park poses and base positions in `chess_robot/config.py` must match the physical table (**640 × 400 mm**, 50 mm cells plus 20 mm rack gaps).
6. Default arm geometry is a **planar 3R** with unequal links **200 / 160 / 180 mm**, bases **55 mm** off the outer edge of the first grid row, and **180°** joint windows per MG995-class servo.

### Startup and emergency stop

**Place each arm at rest by hand before homing it.** MG995 servos cannot report where they are, and a powered servo goes to its target at full speed. The arm therefore stays unpowered until you confirm it is in the rest pose:

- first two links in one straight line along the outside of the long table edge
- last link bent 90° around the short edge

`home` and `run` ask for this whenever an arm has lost servo power: after power-up, `STOP`, a fault, or the emergency stop. Type `yes` only once the arm is in place and your hands are clear. The firmware cannot check your answer: the arm will jump to the rest pose from wherever it really is. While an arm stays powered, homing it again moves slowly and does not ask.

The first time you power a servo, keep it out of the arm. It is built in at its rest angle afterwards (see [assembly](assembly.md#6-fit-the-servos-at-the-right-angle)).

The emergency stop is a normally closed button that cuts servo power itself and also tells both ESP32s. A broken wire counts as a press. See [wiring](wiring.md#emergency-stop).

### Grid labels (mark these on the table)

| Region | Columns | Cell names |
|--------|---------|------------|
| White dead rack | C1–C2 | W1…W16 (W1 at top), 50 mm cells |
| Empty separator | — | **20 mm** gap (not a piece column) |
| Chess play area | C3–C10 | a1…h8 (a1 near White base / bottom) |
| Empty separator | — | **20 mm** gap |
| Black dead rack | C11–C12 | B1…B16 (B1 at top), 50 mm cells |

Rows **R1…R8** run bottom → top (same as chess ranks). Piece columns **C1…C12** run left → right among 50 mm cells only.

## PC serial settings

Default in `RobotConfig`:

- Port: `COM3` (change with `--port` on `python -m chess_robot run`)
- Baud: `115200`
- Response timeout: `20 s`
- Command retries: `1` (timeouts only)

## Motion model

- Fixed tool height (no Z lift axis).
- Three rotary joints per arm (shoulder / elbow / wrist); wire waypoints are
  `[shoulder°, elbow°, wrist°, z_mm, speed, acceleration]`.
- MG995 PWM servos are absolute-position. The arm firmware moves all three
  joints together, so they start and finish each waypoint at the same time. The
  PC relies on that to keep a carried piece within 1 mm of its planned line
  (`chess_robot/arm_path.py`), so PC and arm firmware must be updated together.
  `speed` applies to the joint with the furthest to go, in degrees per second:
  90 for empty travel and 45 while carrying (`CHESS_ROBOT_TRAVEL_DPS`,
  `CHESS_ROBOT_CARRY_DPS`, 30 to 150); `acceleration` / `z_mm` are ignored by the servo build.
- Electromagnet on at source center → planar XY path → magnet off at destination.
- The pickup sensor is read after the magnet switches on (up to three approaches), at the end
  of the carry, and at rest, where it must see nothing. Without a sensor, set
  `CHESS_ROBOT_PICKUP_SENSOR=0`; the camera then notices a lost piece after the move.
- Weak board-cell magnets help snap steel-insert pucks to cell centers after release.
- **Keep-out policy:** only one arm works the table at a time; the opposite arm is parked first
  in an outside L-rest (L1+L2 straight along the long exterior, L3 bent around the short exterior)
  so the arms do not occupy the board or cross each other.

## Camera

### Electromagnet timing

Each transfer stops at the source before switching the electromagnet on, then
holds position for **0.5 seconds**. At the destination it switches the magnet
off and holds for another **0.5 seconds** before parking. The arm controller
enforces these settles before it reports `DONE`, so a delayed PC or USB packet
cannot shorten them.

Tune the defaults only after measured pickup/release trials with
`CHESS_ROBOT_PICKUP_SETTLE_S` and `CHESS_ROBOT_RELEASE_SETTLE_S`.

```powershell
.\venv\Scripts\python.exe -m chess_robot calibrate-camera --output runtime_data/camera_calibration.npz
.\venv\Scripts\python.exe -m chess_robot calibrate-camera --region table --save-corners runtime_data/table_corners.json
.\venv\Scripts\python.exe -m chess_robot calibrate-camera --chessboard
```

`--region board` maps the inner 8×8. `--region table` maps the full 640×400 mm grid including dead racks. Corners can be loaded again with `--corners runtime_data/table_corners.json`, or detected with `--chessboard` (8×8 board only).

Calibration ends by asking for one piece on **a1**. That tells it which way round the camera
stands, which the starting position cannot show. Recalibrate if you calibrated before this step existed.

Look at the result with the pieces in their starting position:

```powershell
python -m chess_robot camera-check --image runtime_data/camera.png
```

It draws the board as the camera sees it and says how close the squares are to being misread.

Light that changes evenly over a square is ignored, and a mismatch is checked three times before the game stops.

Vision verifies **occupancy**, not piece identity. The PC inventory remains authoritative for which physical token is which.

## Precision test (do this before building the second arm)

The tightest slide on a full board leaves **5.4 mm** on each side of a 30 mm puck.
This test shows whether the arm is precise enough for that, and calibrates it.
It takes 36 readings.

1. Print the targets at 100% and check the 100 mm line with a ruler:
   `python -m chess_robot precision-test --sheet targets.pdf`
2. Cut them out and tape each one down with its cross on the centre of its square,
   `+y` pointing to Black's side. Remove all pieces.
3. Fix a pointer (a pin or pen refill) under the centre of the magnet, just clear of the paper.
4. Run `python -m chess_robot precision-test --port COMx --arm white --single-arm`
   and type the `x y` position in millimetres at each stop.
   Leave out `--single-arm` once both arms are built.

The report separates two kinds of error:

- **Scatter** differs from visit to visit. Software cannot remove it. Fix it with
  more precise servos, less gear play, or smaller pucks; the report says which puck size would fit.
- **A constant offset** is removed by calibration. The report prints a new `jointCal`
  table for the arm sketch. Paste it, flash that arm only, and run the test again to confirm.
  Each arm needs its own table.

Readings are saved in `runtime_data/`; `--analyse FILE` prints the report again and
`--puck-mm 25` shows it for another puck size. Practise without hardware using `--mock`.

## Safe first motion sequence

1. `python -m chess_robot reachability`
2. `python -m unittest discover -v`
3. Visual twin: `python -m chess_robot visual --random --paused`
4. Mock stack: `python -m chess_robot simulate --random --games 1 --max-plies 20`
5. Confirm the radio link: `python -m chess_robot status --port COMx` (both arms should report `DONE`).
6. Test the emergency stop: press it and check that `status` reports `emergency stop` for both arms. Release it.
7. With no pieces on the board, place both arms at rest and home them: `python -m chess_robot home --port COMx`. Press the emergency stop once while homed and check that the arms go limp, then home again.
8. Nudge one joint a few degrees and watch it: `python -m chess_robot jog --port COMx --arm white --joint shoulder --deg 5`.
9. Magnet check: `python -m chess_robot magnet --port COMx --arm white --state on` then `--state off`.
10. Run the [precision test](#precision-test-do-this-before-building-the-second-arm).
11. Single supervised transfer of one known puck: `python -m chess_robot transfer --port COMx --arm white --from board:e2 --to board:e4`.
12. Set up the starting position, place both arms at rest, and run `python -m chess_robot check --port COMx`.
13. One supervised game: `python -m chess_robot run --port COMx --games 1`.
14. Only then leave out `--games`, and it plays game after game.

Any bring-up command accepts `--mock` to dry-run the exact sequence with no hardware attached.
With only one arm built, add `--single-arm` to `jog`, `transfer` and `precision-test`.

> Bring-up commands use straight-line motion with no obstacle avoidance — keep the board clear of other pieces during single-transfer tests.

See also:

- [Wiring diagram](wiring.md) — power, ESP-NOW, GPIO pin map
- [Build dimensions](build_dimensions.md) — physical cut list
- [Fault recovery](fault_recovery.md)
