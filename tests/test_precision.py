from __future__ import annotations

import contextlib
import io
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from chess_robot.__main__ import build_parser
from chess_robot.config import ArmId, RobotConfig
from chess_robot.precision import (
    DEFAULT_TARGETS,
    FIRMWARE_SKETCH,
    JointFit,
    Reading,
    analyse,
    corrected_joint_cal,
    format_report,
    load_readings,
    plan_visits,
    save_readings,
    tip_error,
    write_target_sheet,
)


def _readings(arm: ArmId, error: JointFit, noise_mm: float = 0.0, seed: int = 0) -> list[Reading]:
    config = RobotConfig()
    rng = np.random.default_rng(seed)
    readings = []
    for visit in plan_visits(config, arm, DEFAULT_TARGETS, 6):
        dx, dy = tip_error(config.arm(arm), visit.pose, error) + rng.normal(0, noise_mm, 2)
        readings.append(Reading(visit.target, visit.approach, visit.pose, float(dx), float(dy)))
    return readings


PERFECT = JointFit((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
MISCALIBRATED = JointFit((1.5, -2.0, 3.0), (0.02, -0.03, 0.01))


class AnalysisTests(unittest.TestCase):
    def test_calibration_removes_a_constant_error_on_both_arms(self) -> None:
        for arm in ArmId:
            report = analyse(RobotConfig(), arm, _readings(arm, MISCALIBRATED, noise_mm=0.4))
            assert report.calibrated_p95_mm is not None
            self.assertGreater(report.total_p95_mm, 8.0)
            self.assertLess(report.calibrated_p95_mm, 1.5)
            self.assertIn("once calibrated", format_report(report))

    def test_scatter_is_not_blamed_on_calibration(self) -> None:
        report = analyse(RobotConfig(), ArmId.WHITE, _readings(ArmId.WHITE, PERFECT, noise_mm=4.0))
        self.assertGreater(report.scatter_p95_mm, 6.0)
        self.assertIn("not precise enough", format_report(report))

    def test_precise_arm_passes(self) -> None:
        report = analyse(RobotConfig(), ArmId.WHITE, _readings(ArmId.WHITE, PERFECT, noise_mm=0.5))
        self.assertIn("precise enough as it is", format_report(report))

    def test_gear_play_shows_as_shift_with_direction(self) -> None:
        readings = [
            Reading(r.target, r.approach, r.pose, 2.0 if r.approach == "up" else -2.0, 0.0)
            for r in _readings(ArmId.WHITE, PERFECT)
        ]
        self.assertAlmostEqual(analyse(RobotConfig(), ArmId.WHITE, readings).play_mm, 4.0)

    def test_one_reading_per_target_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            analyse(RobotConfig(), ArmId.WHITE, _readings(ArmId.WHITE, PERFECT)[:6])

    def test_corrected_table_cancels_the_error_in_firmware_terms(self) -> None:
        """Run the firmware's angle->pulse formula on a servo with a known error."""
        sketch = FIRMWARE_SKETCH.read_text(encoding="utf-8")
        table = corrected_joint_cal(sketch, MISCALIBRATED)
        rows = re.findall(r"\{(-?\d+), ([\d.]+)f, ([\d.]+)f, ([+-]1), 500, 2500\}", table)
        self.assertEqual(len(rows), 3)
        for (mid_us, mid_deg, slope, direction), offset, scale in zip(
            rows, MISCALIBRATED.offset_deg, MISCALIBRATED.scale, strict=True
        ):
            for wanted in (float(mid_deg) - 60.0, float(mid_deg), float(mid_deg) + 60.0):
                turn = (wanted - float(mid_deg)) * int(direction)
                pulse = int(mid_us) + turn * float(slope)
                as_commanded_before = int(direction) * (pulse - 1500) / 11.111
                actual = float(mid_deg) + as_commanded_before * (1 + scale) + offset
                self.assertAlmostEqual(actual, wanted, delta=0.1)


class VisitTests(unittest.TestCase):
    def test_each_target_is_approached_from_both_directions_within_limits(self) -> None:
        config = RobotConfig()
        for arm in ArmId:
            cfg = config.arm(arm)
            visits = plan_visits(config, arm, DEFAULT_TARGETS, 2)
            self.assertEqual({v.approach for v in visits if v.target == "d4"}, {"up", "down"})
            for visit in visits:
                for pose in (visit.approach_pose, visit.pose):
                    self.assertTrue(-90 <= pose.shoulder_deg <= 90)
                    self.assertTrue(cfg.elbow_limits_deg[0] <= pose.elbow_deg <= 180)
                    self.assertTrue(cfg.wrist_limits_deg[0] <= pose.wrist_deg <= 180)


class CommandTests(unittest.TestCase):
    def _run(self, argv: list[str], answers: list[str]) -> tuple[int, str]:
        args = build_parser().parse_args(["precision-test", *argv])
        out = io.StringIO()
        with mock.patch("builtins.input", side_effect=answers), contextlib.redirect_stdout(out):
            code = args.function(args)
        return code, out.getvalue()

    def test_guided_run_saves_and_reanalyses(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
            "os.environ", {"CHESS_ROBOT_JOURNAL": str(Path(tmp) / "j.jsonl")}
        ):
            path = str(Path(tmp) / "r.json")
            base = ["--mock", "--single-arm", "--output", path]
            code, out = self._run(
                [*base, "--visits", "2"], ["", "oops", "1,5 -2", *["6 -5"] * 10, "s"]
            )
            self.assertEqual(code, 0, out)
            self.assertIn("11 readings", out)
            self.assertIn("jointCal", out)
            self.assertNotIn("BLACK", (Path(tmp) / "j.jsonl").read_text(encoding="utf-8"))
            code, again = self._run(["--analyse", path], [])
            self.assertEqual(code, 0)
            self.assertIn("11 readings", again)

    def test_quitting_early_keeps_what_was_measured(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
            "os.environ", {"CHESS_ROBOT_JOURNAL": str(Path(tmp) / "j.jsonl")}
        ):
            path = Path(tmp) / "r.json"
            code, out = self._run(["--mock", "--output", str(path)], ["", "1 1", "q"])
            self.assertEqual(code, 1)
            self.assertIn("No result", out)
            self.assertEqual(len(load_readings(path)[1]), 1)

    def test_readings_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "r.json"
            readings = _readings(ArmId.BLACK, MISCALIBRATED)
            save_readings(path, ArmId.BLACK, readings)
            self.assertEqual(load_readings(path), (ArmId.BLACK, readings))

    def test_target_sheet_has_valid_offsets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.pdf"
            write_target_sheet(path, (*DEFAULT_TARGETS, "c3"))
            data = path.read_bytes()
            self.assertIn(b"/Count 2", data)
            start = int(data.rsplit(b"startxref\n", 1)[1].split(b"\n")[0])
            self.assertTrue(data[start:].startswith(b"xref"))


if __name__ == "__main__":
    unittest.main()
