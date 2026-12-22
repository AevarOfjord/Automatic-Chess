# Fault recovery playbook

When the PC raises a fault, motion stops. Do **not** clear the fault until the physical table matches the logical board.

## Common fault sources

| Symptom | Likely cause | Operator action |
|---------|--------------|-----------------|
| `gateway timeout` | Serial disconnect or wrong port | Check USB and COM port; PC retries timeouts once by default |
| `radio timeout` | The gateway works, but the arm's ESP32 is off, out of range, or has the wrong address | Check its power and `robot_ids.h` |
| `pickup sensor did not detect a piece` | Three tries missed: empty square, weak magnet, sensor wiring | Inspect magnet, puck and sensor; re-seat the puck |
| `dropped the piece` | The puck came off the magnet on the way | Put it back; lower `CHESS_ROBOT_CARRY_DPS` if it happens again |
| `still senses a piece at rest` | The puck stuck to the magnet, or the sensor is stuck | Remove it by hand; check the sensor |
| `camera mismatch` | Piece slid, wrong square, lighting, stale calibration | Align pieces to logical board; recalibrate if needed |
| `cannot plan carry` | Crowded geometry / clearance too tight | Free blocked corridor; inspect trajectory clearance settings |
| `cannot reach …` | Kinematics / park / base mis-config | Run reachability; verify `config.py` against table |
| `emergency stop` | Button pressed, button unplugged, or a broken wire | Clear the danger, release the button, then follow the checklist. If the button is out, check the GPIO 32 wire |
| `position unknown` | The arm lost servo power, so it may have been moved | Place it at rest by hand, then home it |
| `Stockfish is not installed` / `keeps failing` | No engine, or it crashed twice in a row | Run `python setup_stockfish.py`, or pass `--engine` |

## Operator checklist

1. **Stop** — confirm both arms are stopped and magnets off.
2. **Read** the fault string (console or journal).
3. **Inspect** the table:
   - Every occupied square matches the PC board position.
   - Dead-piece slots match inventory (`W1…` / `B1…` order).
   - No pucks left between squares or under tools.
4. **Restore** any displaced puck to the square/slot the PC expects.
5. **Place both arms at rest by hand**, then home them. A fault cuts servo power, so the software asks you to confirm each arm.
6. **Vision check** — overhead occupancy must match `board.piece_map()` squares.
7. **Continue the game:**

   ```powershell
   python -m chess_robot run --port COMx --resume
   ```

   You only need this command after closing the program. While it is still open, it prints
   where every piece belongs and waits: put them back, then press Enter. It reconnects the
   gateway, camera and engine, asks you to confirm both arms, and checks the board by camera
   before it moves a piece.

The last position is saved in `runtime_data/game_state.json`. During a board reset it is saved
after every piece, so a stopped reset continues where it was too.

If no legal move can be slid to its square, that is not a fault: the game ends without a result
(`*`), the board is reset, and the next game starts.

## What the software will not do automatically

- Guess piece **identity** from the camera (occupancy only).
- Rewrite inventory from a messy table without operator help.
- Parallel dual-arm work after a fault (keep-out remains serialized).

## Journal

Commands and responses append to `runtime_data/command_journal.jsonl`.  
When the file exceeds ~5 MB it rotates to `command_journal.jsonl.1`.  
Use the journal to see the last successful transfer before a fault.

## Prevention habits

- Run visual + unit tests after any planner or geometry change.
- Keep one arm parked while the other transfers (enforced in software).
- Recalibrate the camera after moving the mount or changing lighting.
- Prefer mock simulation overnight; physical unattended loops only after supervised games are reliable.
- Mock hardware is a strict twin: a blocked XY corridor faults instead of sliding through pieces. Use `--force-path` only for chess-logic tests.
