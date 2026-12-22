"""Safety behaviour of the real arm sketch, compiled for the PC with stub libraries."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HOST = Path(__file__).resolve().parent / "firmware_host"
COMPILER = shutil.which("g++") or shutil.which("clang++")

ESTOP, RAIL, MAGNET = 32, 27, 23
SERVO_PINS = (13, 25, 26)
REST_US = {13: 1000, 25: 2500, 26: 1500}  # jointCal pulse widths for -45 / 0 / 90 deg
BOOT = [f"pin {ESTOP} 0", "boot", "run 100"]  # 0 = loop closed = healthy


def send(action: str, command_id: str = "", **payload: object) -> str:
    body = {"id": command_id or action.lower(), "arm": "WHITE", "action": action, "payload": payload}
    return "send " + json.dumps(body)


HOMED = [*BOOT, send("HOME", at_rest=True), "run 2000"]
PARK = send("PARK", p=[0, 90, 90, 0, 100, 0])


@unittest.skipUnless(COMPILER, "needs a C++ compiler")
class ArmFirmwareSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.binary = os.path.join(cls.tmp.name, "arm_host")
        built = subprocess.run(
            [COMPILER, "-std=c++17", "-I", str(HOST), str(HOST / "arm_host.cpp"), "-o", cls.binary],
            capture_output=True,
            text=True,
        )
        if built.returncode:
            raise AssertionError(built.stderr)

    def play(self, *lines: str) -> list[tuple[int, str, str]]:
        """Run a script; return (time_ms, kind, rest) events."""
        out = subprocess.run(
            [self.binary], input="\n".join(lines) + "\n", capture_output=True, text=True, timeout=30
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        events = []
        for line in out.stdout.splitlines():
            if not line[:1].isdigit():
                continue  # serial monitor text, such as the board's address
            when, kind, rest = line.split(" ", 2)
            events.append((int(when), kind, rest))
        return events

    def statuses(self, events: list[tuple[int, str, str]], command_id: str) -> list[tuple[str, str]]:
        found = [json.loads(rest) for _, kind, rest in events if kind == "status"]
        return [(s["status"], s.get("detail", "")) for s in found if s["id"] == command_id]

    def rail_on_times(self, events: list[tuple[int, str, str]]) -> list[int]:
        return [when for when, kind, rest in events if (kind, rest) == ("pin", f"{RAIL} 1")]

    def assert_rail_off_at_end(self, events: list[tuple[int, str, str]]) -> None:
        changes = [rest for _, kind, rest in events if kind == "pin" and rest.startswith(f"{RAIL} ")]
        self.assertEqual(changes[-1:], [f"{RAIL} 0"])

    # --- startup ---------------------------------------------------------

    def test_home_after_boot_is_refused_until_arm_is_confirmed_at_rest(self) -> None:
        events = self.play(*BOOT, send("HOME"), "run 2000")
        self.assertEqual(self.statuses(events, "home"), [("FAULT", "position unknown")])
        self.assertEqual(self.rail_on_times(events), [])

    def test_no_other_motion_can_power_an_arm_whose_position_is_unknown(self) -> None:
        for command in (PARK, send("EXECUTE_TRAJECTORY", "park", p=[[0, 90, 90, 0, 100, 0]])):
            events = self.play(*BOOT, command, "run 2000")
            self.assertEqual(self.statuses(events, "park"), [("FAULT", "position unknown")])
            self.assertEqual(self.rail_on_times(events), [])

    def test_confirmed_home_sends_rest_pulses_before_power(self) -> None:
        events = self.play(*HOMED)
        self.assertEqual(self.statuses(events, "home")[-1], ("DONE", ""))
        (powered,) = self.rail_on_times(events)
        first_pulse = {}
        for when, kind, rest in events:
            if kind == "servo":
                pin, us = map(int, rest.split())
                self.assertEqual(us, REST_US[pin])
                first_pulse.setdefault(pin, when)
        self.assertEqual(set(first_pulse), set(SERVO_PINS))
        # Two 50 Hz frames, so every servo has seen its target when power arrives.
        self.assertGreaterEqual(powered - max(first_pulse.values()), 40)

    def test_home_from_a_known_position_moves_slowly(self) -> None:
        events = self.play(*HOMED, PARK, "run 3000", send("HOME", "again"), "run 6000")
        self.assertEqual(self.statuses(events, "again")[-1][0], "DONE")
        started = next(
            when for when, kind, rest in events
            if kind == "status" and '"again"' in rest and "STARTED" in rest
        )
        finished = max(when for when, kind, rest in events if kind == "status" and '"again"' in rest)
        # The elbow has 90 degrees to cover.
        self.assertGreater(finished - started, 2000)

    def test_confirmation_does_not_override_a_known_position(self) -> None:
        events = self.play(*HOMED, PARK, "run 3000", send("HOME", "again", at_rest=True), "run 50")
        elbow = [int(rest.split()[1]) for _, kind, rest in events if kind == "servo" and rest.startswith("25 ")]
        self.assertGreater(elbow[-1], 1300)  # still near 90 deg, not snapped to rest

    def test_stop_forgets_the_position(self) -> None:
        events = self.play(*HOMED, send("STOP"), "run 50", PARK, "run 50", send("HOME", "again"), "run 2000")
        self.assertEqual(self.statuses(events, "stop")[-1][0], "DONE")
        self.assertEqual(self.statuses(events, "park"), [("FAULT", "position unknown")])
        self.assertEqual(self.statuses(events, "again"), [("FAULT", "position unknown")])
        self.assert_rail_off_at_end(events)
        self.assertEqual(sum(kind == "detach" for _, kind, _ in events), 3)

    def test_stop_works_while_the_servos_are_powering_up(self) -> None:
        events = self.play(*BOOT, send("HOME", at_rest=True), "run 100", send("STOP"), "run 2000")
        self.assertEqual(self.statuses(events, "stop")[-1][0], "DONE")
        self.assert_rail_off_at_end(events)

    # --- emergency stop --------------------------------------------------

    def test_open_estop_loop_cuts_power_and_magnet_during_motion(self) -> None:
        events = self.play(
            *HOMED, send("SET_MAGNET", on=True, settle_ms=0), "run 5", PARK, "run 200",
            f"pin {ESTOP} 1", "run 1000",
        )
        self.assertEqual(self.statuses(events, "park")[-1], ("FAULT", "emergency stop"))
        self.assert_rail_off_at_end(events)
        self.assertIn(("pin", f"{MAGNET} 0"), [(kind, rest) for _, kind, rest in events])
        moving_since = next(w for w, k, r in events if k == "status" and '"park"' in r)
        cut = max(w for w, k, r in events if (k, r) == ("pin", f"{RAIL} 0"))
        self.assertLessEqual(cut - (moving_since + 200), 20)

    def test_missing_estop_wire_blocks_home(self) -> None:
        events = self.play(f"pin {ESTOP} 1", "boot", "run 100", send("HOME", at_rest=True), "run 2000")
        self.assertEqual(self.statuses(events, "home"), [("FAULT", "emergency stop")])
        self.assertEqual(self.rail_on_times(events), [])

    def test_releasing_the_button_does_not_restart_the_arm(self) -> None:
        events = self.play(
            *HOMED, f"pin {ESTOP} 1", "run 100", f"pin {ESTOP} 0", "run 1000",
            PARK, "run 100", send("HOME", "again"), "run 100",
        )
        self.assertEqual(self.statuses(events, "park"), [("FAULT", "position unknown")])
        self.assertEqual(self.statuses(events, "again"), [("FAULT", "position unknown")])
        self.assertEqual(len(self.rail_on_times(events)), 1)

    def test_confirmed_home_recovers_after_the_button_is_released(self) -> None:
        events = self.play(
            *HOMED, f"pin {ESTOP} 1", "run 100", f"pin {ESTOP} 0", "run 100",
            send("HOME", "again", at_rest=True), "run 2000",
        )
        self.assertEqual(self.statuses(events, "again")[-1][0], "DONE")

    def test_magnet_stays_off_while_estop_is_open(self) -> None:
        events = self.play(
            f"pin {ESTOP} 1", "boot", "run 100", send("SET_MAGNET", on=True, settle_ms=0), "run 100"
        )
        self.assertEqual(self.statuses(events, "set_magnet"), [("FAULT", "emergency stop")])
        self.assertNotIn(("pin", f"{MAGNET} 1"), [(kind, rest) for _, kind, rest in events])

    def test_electrical_blip_shorter_than_the_filter_is_ignored(self) -> None:
        events = self.play(*HOMED, f"pin {ESTOP} 1", "run 2", f"pin {ESTOP} 0", "run 100")
        self.assertEqual(self.statuses(events, "home")[-1][0], "DONE")
        self.assertEqual([r for _, k, r in events if k == "pin"], [f"{RAIL} 1"])

    def test_status_names_the_reason_for_a_fault(self) -> None:
        events = self.play(*HOMED, f"pin {ESTOP} 1", "run 100", send("STATUS"), "run 10")
        self.assertEqual(self.statuses(events, "status"), [("FAULT", "emergency stop")])

    # --- telemetry and lost replies ----------------------------------------

    def test_status_reports_joint_angles_within_one_packet(self) -> None:
        events = self.play(*HOMED, PARK, "run 3000", send("STATUS"), "run 10")
        reply = [rest for _, kind, rest in events if kind == "status" and '"status"' in rest][-1]
        self.assertEqual(json.loads(reply)["telemetry"]["deg"], [0, 90, 90])
        self.assertLess(len(reply), 200)

    def test_lost_fault_reply_is_repeated(self) -> None:
        bad = send("EXECUTE_TRAJECTORY", "bad", p=[])
        events = self.play(*HOMED, bad, "run 10", bad, "run 10")
        self.assertEqual(
            self.statuses(events, "bad")[1:], [("FAULT", "invalid trajectory")] * 2
        )

    def test_forgotten_magnet_switches_itself_off(self) -> None:
        events = self.play(*HOMED, send("SET_MAGNET", on=True, settle_ms=500), "run 70000")
        on, off = (
            next(when for when, kind, rest in events if (kind, rest) == ("pin", f"{MAGNET} {level}"))
            for level in (1, 0)
        )
        self.assertAlmostEqual(off - on, 60000, delta=10)

    def test_resending_a_finished_command_does_not_move_again(self) -> None:
        events = self.play(*HOMED, PARK, "run 3000", PARK, "run 3000")
        replies = self.statuses(events, "park")
        self.assertEqual(replies[-2:], [("DONE", ""), ("DONE", "duplicate suppressed")])
        self.assertEqual([status for status, _ in replies].count("STARTED"), 1)


if __name__ == "__main__":
    unittest.main()
