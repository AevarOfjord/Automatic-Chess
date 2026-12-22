"""Measures the exported STL files against the sizes the motion planner relies on.

Needs no CAD library: it catches a changed link length or outline when nobody ran
``python cad/build_parts.py`` afterwards.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

from chess_robot import clearance
from chess_robot.config import RobotConfig

CAD = Path(__file__).resolve().parents[1] / "cad"
sys.path.insert(0, str(CAD))

import dimensions as d  # noqa: E402

TOLERANCE = 0.06  # the export replaces curves by short straight lines


def points(name: str) -> np.ndarray:
    """All corner points of a binary STL, as rows of x, y, z."""
    data = (CAD / "stl" / f"{name}.stl").read_bytes()
    count = int.from_bytes(data[80:84], "little")
    record = np.dtype([("normal", "<f4", 3), ("corner", "<f4", (3, 3)), ("unused", "<u2")])
    return np.frombuffer(data, record, count, 84)["corner"].reshape(-1, 3).astype(float)


def outside(xy: np.ndarray, length: float, end_radii: tuple[float, float], half: float) -> float:
    """How far the part reaches beyond the planner's outline: two discs and a bar."""
    x, y = xy[:, 0], xy[:, 1]
    bar = np.hypot(x - np.clip(x, 0, length), y) - half
    near = np.hypot(x, y) - end_radii[0]
    far = np.hypot(x - length, y) - end_radii[1]
    return float(np.minimum(bar, np.minimum(near, far)).max())


class PrintedPartsTests(unittest.TestCase):
    def assert_circle(self, part: np.ndarray, x: float, radius: float) -> None:
        """A round hole or boss of this radius is centred on (x, 0)."""
        around = part[:, :2] - (x, 0)
        on_circle = around[np.abs(np.hypot(*around.T) - radius) < 0.005]
        sectors = np.unique((np.degrees(np.arctan2(on_circle[:, 1], on_circle[:, 0])) // 45) % 8)
        self.assertEqual(len(sectors), 8, f"no circle of radius {radius} at x = {x}")

    def test_axis_distances_match_the_kinematics(self) -> None:
        for arm in (RobotConfig().white_arm, RobotConfig().black_arm):
            link_1, link_2, link_3 = points("link_1"), points("link_2"), points("link_3")
            self.assert_circle(link_1, 0.0, d.LARGE.bore / 2)
            self.assert_circle(link_1, arm.link_1_mm, d.SMALL.bore / 2)
            for x in (0.0, arm.link_2_mm):
                self.assert_circle(link_2, x, d.SMALL.boss / 2)
            self.assert_circle(link_3, 0.0, d.SMALL.bore / 2)
            self.assert_circle(link_3, arm.link_3_mm, d.M3 / 2)  # the magnet's screw

    def test_links_stay_inside_the_outlines_used_for_clearance(self) -> None:
        joint, half = clearance.JOINT_RADIUS_MM, clearance.LINK_HALF_WIDTH_MM
        shoulder, upper = clearance.SHOULDER_RADIUS_MM, clearance.UPPER_ARM_HALF_WIDTH_MM
        lower = clearance.LOWER_LINK_HALF_WIDTH_MM
        for name, length, ends, width in (
            ("link_1", d.L1, (shoulder, joint), upper),
            ("link_2", d.L2, (lower, lower), lower),
            ("link_3", d.L3, (joint, clearance.TIP_RADIUS_MM), half),
            ("tool_head", 0.0, (clearance.TOOL_RADIUS_MM,) * 2, 0.0),
            ("bearing_ring", 0.0, (joint, joint), 0.0),
            ("shoulder_ring", 0.0, (shoulder, shoulder), 0.0),
        ):
            with self.subTest(part=name):
                self.assertLess(outside(points(name)[:, :2], length, ends, width), TOLERANCE)

    def test_heights_leave_room_between_the_levels(self) -> None:
        link_2 = points("link_2")[:, 2]
        # Printed hubs up: the underside of link 2 is at 0 and the hubs at the top.
        self.assertAlmostEqual(np.ptp(link_2), d.Z_BEARING_TOP - 0.3 - d.Z_LOWER_BOTTOM, places=2)
        for name in ("link_1", "link_3"):
            self.assertAlmostEqual(np.ptp(points(name)[:, 2]), d.Z_SERVO - d.Z_UPPER, places=2)
        self.assertGreater(d.Z_RING, d.Z_LOWER_TOP)
        self.assertGreater(d.Z_LOWER_BOTTOM, d.PUCK_H + 2)
        self.assertGreater(d.Z_MAGNET_FACE, d.PUCK_H)

    def test_puck_has_the_diameter_the_planner_uses(self) -> None:
        size = np.ptp(points("puck"), axis=0)
        self.assertAlmostEqual(size[0], d.PUCK_D, delta=TOLERANCE)
        self.assertAlmostEqual(size[2], d.PUCK_H, places=3)

    def test_servo_shaft_reaches_into_the_horn(self) -> None:
        self.assertGreaterEqual(d.SPLINE_GRIP, 3.0)
        self.assertLess(d.SPLINE_GRIP, d.HORN_H)
        # The horn's screw heads stay below the servo.
        self.assertLess(d.Z_HORN_BOTTOM + 2.5 + d.HORN_SCREW_HEAD, d.Z_SERVO - d.SERVO_FLANGE_TO_BOSS)


if __name__ == "__main__":
    unittest.main()
