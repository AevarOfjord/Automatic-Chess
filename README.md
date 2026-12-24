# Dual-Arm Chess Robot

Two opposing **planar 3R arms** that *slide* chess pieces on a table. Magnets are **fixed-Z** — there is no lift. If a knight (or a crowded capture) has no collision-free XY corridor, that engine move is skipped and another legal move is played.

The PC owns chess, the 32-token inventory, IK, and recovery. Two ESP32s only execute motion.

[Repository](https://github.com/AevarOfjord/Automatic-Chess) · License: [MIT](LICENSE)

![Digital twin: both 3R arms sliding pieces on the 640x400 mm table, with live XY path overlays](Images/simulator.gif)

*Headless capture of `python -m chess_robot visual --random` — regenerate with `make record-gif`.*

<p align="center">
  <img src="Images/Assembly_2026-Jul-12_05-00-20PM-000_CustomizedView53060410516.png" alt="CAD: dual planar arms over the chess table and dead-piece racks" width="72%">
</p>

<p align="center">
  <img src="Images/simulator.png" alt="Control-board twin: planned paths, racks, and both arms" width="48%">
  <img src="Images/Assembly_2026-Jul-12_05-18-05PM-000_CustomizedView8716539026.png" alt="CAD: one 3R arm, side view" width="48%">
</p>

## Try it (no Stockfish, no hardware)

```powershell
make install
make run
```

`make run` launches the visual twin with **random legal moves** (`--random --seed 1`). That path is the showcase: it must work on a fresh clone.

Want Stockfish instead?

```powershell
python setup_stockfish.py
.\venv\Scripts\python.exe -m chess_robot visual
```

Keyboard: `Space` play/pause · `N` step · `S` skip · `R` reset · `L` auto-loop · `P` paths · `+/-` speed · `Esc` quit.

## Why the planar constraint is the project

Most chess robots pick pieces up. These arms cannot. Every transfer is one magnet-on slide in XY:

- Empty-square A* plus a lane in the 30 mm table border for detours
- Joint waypoints that keep the magnet within 1 mm of the planned line, without switching posture mid-carry
- The twin moves the joints and lets the magnet follow, so a carry that strays is visible
- One arm works; the other is parked (keep-out)
- Blocked legal moves are skipped and counted, not forced through pieces
- A missed piece is fetched again; a dropped or stuck one stops the arm (pickup sensor)
- Mock hardware faults on a blocked corridor the same way real arms would (`--force-path` is chess-logic only)

Promotion keeps the same physical pawn puck. Captures fill `W1…W16` / `B1…B16` in order.

## Architecture

```mermaid
flowchart LR
  PC["PC chess_robot<br/>chess · inventory · XY paths · IK"]
  GW["ESP32 gateway<br/>USB JSON ↔ ESP-NOW"]
  W["White arm ESP32"]
  B["Black arm ESP32"]
  PC -->|newline JSON| GW
  GW --> W
  GW --> B
```

| Layer | Owns |
|-------|------|
| PC | Rules, 32 tokens, trajectories, occupancy check, recovery |
| Gateway | Routing only — radio ACK is not DONE |
| Arms | Servo motion, magnet, e-stop, 20 s watchdog |

```
chess.Board + PhysicalInventory
        ▼
ChessMovePlanner → PhysicalTransfer[]
        ▼
park opposite arm → XY path → smooth joint path → SET_MAGNET
        ▼
BoardVision occupancy  →  commit
```

## Table (640 × 400 mm)

50 mm cells, **20 mm** gaps between racks and the board. Rows **R1…R8** bottom → top.

| Region | Columns | Labels |
|--------|---------|--------|
| White dead rack | C1–C2 | W1…W16 |
| Chessboard | C3–C10 | a1…h8 |
| Black dead rack | C11–C12 | B1…B16 |

## Setup extras

- `make test` — unit tests
- `make firmware-sync` — copy `firmware/robot_ids.h` into both Arduino sketches
- `make record-gif` — rewrite `Images/simulator.gif` (needs Pillow)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Useful visual flags: `--paused`, `--speed 2`, `--max-plies 20`, `--seed 7`.

## Build it

1. [Parts list](docs/parts_list.md): what to buy and print
2. [Assembly guide](docs/assembly.md): from the first print to the first game
3. [Wiring](docs/wiring.md): power, emergency stop, magnet and sensor

Printable files are in [`cad/stl`](cad/stl), editable ones in [`cad/step`](cad/step), and the board and puck artwork in [`cad/print`](cad/print).
The parts have been checked in CAD and in simulation, but not printed yet.

## A second design

[`lifting_robot/`](lifting_robot/README.md) holds a separate robot whose arms grip pieces and lift them: printable parts, hardware list and build steps.
It has [its own software](lifting_robot/software.md), has not been built, and shares no parts with the robot described here.

<p align="center">
  <img src="Images/cad_assembly.png" alt="CAD: printable arms, board and camera frame" width="72%">
</p>

## Checks and hardware

```powershell
python -m chess_robot reachability
python -m chess_robot simulate --random --games 1 --max-plies 40
python -m unittest discover -v
```

Supervised bring-up (each command accepts `--mock`):

```powershell
python -m chess_robot status
python -m chess_robot home
python -m chess_robot jog --arm white --joint shoulder --deg 5
python -m chess_robot transfer --arm white --from board:e2 --to board:e4
python -m chess_robot precision-test --arm white --single-arm
```

Then play:

```powershell
python -m chess_robot calibrate-camera
python -m chess_robot check
python -m chess_robot run --games 1
```

`check` tests the engine, the camera and both arms and says what is wrong. After a fault, `run`
shows where every piece belongs and continues once you have put them back; `run --resume` does the
same after a restart, also halfway through a board reset. Finished games are added to
`runtime_data/games.pgn`, which any chess program opens.

Run the [precision test](docs/hardware.md#precision-test-do-this-before-building-the-second-arm) on the first arm before building the second.

Default geometry: **200 / 160 / 180 mm** links, 180° MG995 joints, 55 mm base setback.

Docs: [parts list](docs/parts_list.md) · [assembly](docs/assembly.md) · [architecture](docs/architecture.md) · [hardware](docs/hardware.md) · [wiring](docs/wiring.md) · [dimensions](docs/build_dimensions.md) · [faults](docs/fault_recovery.md)

Env: `CHESS_ROBOT_PORT`, `CHESS_ROBOT_BAUD`, `CHESS_ROBOT_TIMEOUT_S`, `CHESS_ROBOT_RETRIES`, `CHESS_ROBOT_JOURNAL`, `CHESS_ROBOT_ENGINE`, `CHESS_ROBOT_TRAVEL_DPS`, `CHESS_ROBOT_CARRY_DPS`, `CHESS_ROBOT_PICKUP_SENSOR`, `CHESS_ROBOT_PICKUP_ATTEMPTS`.
