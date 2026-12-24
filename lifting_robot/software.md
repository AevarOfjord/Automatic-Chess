# Running the lifting robot

One computer runs both arms over USB. There is no microcontroller to program.

**This has only run on simulated servos.** The speeds, forces and tolerances are starting values, so go through the steps below in order, with a hand near the stop button.

## Install

You need Python 3.11 or newer. In the repository's folder:

```
pip install -r requirements.txt
python setup_stockfish.py
python -m lifting_robot play --mock --random --games 1 --max-moves 10
```

The last line plays on simulated arms, so you can try it before you own any hardware.

Commands find the USB adapters by themselves. If yours are not found, name them: `--port COM5 --port COM6`.

## One servo

You can do this with a single servo, before you print anything.
Connect **one** servo to an adapter. The ST3215 takes 12 V, the SC09 takes 6 V. Set the adapter's jumper to B.

| Command | What it does |
|---------|--------------|
| `python -m lifting_robot servo list` | Shows every servo with its angle, voltage and temperature. Moves nothing |
| `python -m lifting_robot servo test` | Turns 15 degrees each way and says how exactly it got there |
| `python -m lifting_robot servo number 3` | Gives the servo its number. New ones are all number 1 |
| `python -m lifting_robot servo center` | Turns to the middle of its travel and holds it |

A servo at the wrong voltage is reported and not moved. By then it already has that voltage, so check the converter with a multimeter first.

## One arm

1. **Read everything:** `python -m lifting_robot check`. It moves nothing.
2. **Teach it:** `python -m lifting_robot calibrate --arm ivory`. The arm is limp, and you hold its fingers around a pawn on five squares. Only the fingers move by themselves, at the end.
3. **Without pieces:** `python -m lifting_robot reach --arm ivory`. It holds its fingers over the corners and the trays.
4. **With one piece:** `python -m lifting_robot carry --arm ivory e2 e5 --times 5`. Then measure how far the piece stands from the middle of e2. Under 4 mm is needed.

These run at 30 % speed. Add `--speed 0.6` once they work.
Do this with the first arm before you build the second. With one arm plugged in, move the other one out of the way.

## A game

```
python -m lifting_robot play --games 1
```

Set up the board, with a spare queen of each color in the first place of its owner's trays: far left, nearest row.
The game runs at 60 % speed. Useful additions: `--speed 0.3`, `--elo 1500`, `--think 0.5`, `--random`.

After a game the arms put every piece back. Without `--games` they start the next one.
Finished games are added to `runtime_data/lifting_games.pgn`.

**Promotion:** the arm brings the spare queen. If it is in play, it uses a captured piece of the right kind. If there is none, the pawn stays and the program tells you what it plays as.

## When it stops

The arms stop when you press the button, or when a servo is blocked, silent, too hot or reports a fault.

1. The program says why, and prints how the table has to look.
2. Take any piece out of the fingers. Put the pieces where the picture shows.
3. Turn the arms by hand to their rest place.
4. Type `go`. The game goes on with the same move.

If you closed the program, use `python -m lifting_robot play --resume`.
Ctrl+C also stops the arms, but they stay powered. Press the stop button before you touch them.

## What it does not notice

- **There is no camera.** The program trusts that the pieces stand where it put them.
- **A missed or dropped piece** is noticed only if the fingers stop at a clearly different place with and without a knob between them. `calibrate` measures this and tells you. In the drawings the difference is small.
- **Hands.** Nothing senses a person. The big servos are held to half their force, but keep clear.

## If something is off

| It says | Try |
|---------|-----|
| the readings do not agree with the board | Hold the arm over the right squares, with its elbow on its own right-hand side |
| the lift servo runs out of travel | Follow the message: center the servo with the gear off, then refit the gear with the head halfway up |
| stopped ... degrees from its target | Look for friction or a tight cable, then raise `force` or `tolerance` in `robot.py` a little |
| cannot follow | Something is in the way, or the speed is too high for the servo |
| no USB servo adapter found | Check the cable, the jumper (B) and the driver |

The settings are at the top of [`robot.py`](robot.py).

| File | Holds |
|------|-------|
| `bus.py` | The servo protocol |
| `geometry.py` | Where everything stands, joint limits, keeping the arms apart |
| `calibration.py` | From servo counts to angles |
| `robot.py` | Motion and every safety stop |
| `pieces.py`, `game.py` | Carries, trays, resets, saved games |
| `simulation.py` | Simulated servos and table |
