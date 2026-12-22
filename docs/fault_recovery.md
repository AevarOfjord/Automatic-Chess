# Fault recovery playbook

When the PC raises a fault, motion stops. Do **not** clear the fault until the physical table matches the logical board.

## Common fault sources

| Symptom | Likely cause | Operator action |
|---------|--------------|-----------------|
| `gateway timeout` | Serial disconnect, wrong port, arm powered off | Check USB, COM port, power; PC retries timeouts once by default |
| `pickup sensor did not detect a piece` | Missed grab, empty square, sensor wiring | Inspect magnet, puck, sensor; re-seat puck; home and retry |
| `camera mismatch` | Piece slid, wrong square, lighting, stale calibration | Align pieces to logical board; recalibrate if needed |
| `cannot plan puck path` | Crowded geometry / clearance too tight | Free blocked corridor; inspect trajectory clearance settings |
| `cannot reach …` | Kinematics / park / base mis-config | Run reachability; verify `config.py` against table |
| `emergency stop` | Button pressed, button unplugged, or a broken wire | Clear the danger, release the button, then follow the checklist. If the button is out, check the GPIO 32 wire |
| `position unknown` | The arm lost servo power, so it may have been moved | Place it at rest by hand, then home it |
| `system is faulted` | Previous unrecovered fault | Complete the checklist below |

## Operator checklist

1. **Stop** — confirm both arms are stopped and magnets off.
2. **Read** the fault string (`GameManager.last_fault` or console / journal).
3. **Inspect** the table:
   - Every occupied square matches the PC board position.
   - Dead-piece slots match inventory (`W1…` / `B1…` order).
   - No pucks left on buffers or under tools.
4. **Restore** any displaced puck to the square/slot the PC expects.
5. **Place both arms at rest by hand**, then home them. A fault cuts servo power, so the software asks you to confirm each arm.
6. **Vision check** — overhead occupancy must match `board.piece_map()` squares.
7. **Continue the game:**

   ```powershell
   python -m chess_robot run --port COMx --resume
   ```

   The last position the camera confirmed is saved in `runtime_data/game_state.json`.
   When the program stops it prints that position and the rack contents, so you can
   put the pieces back. It checks the board by camera before it moves a piece.

If the fault happened while the board was being reset, set up the starting
position by hand and start without `--resume`.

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
