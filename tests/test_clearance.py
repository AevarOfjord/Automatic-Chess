from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np

from chess_robot.arm_path import ArmPathPlanner, _angles
from chess_robot.clearance import ArmClearance
from chess_robot.config import ArmId, RobotConfig
from chess_robot.geometry import BoardLayout, JointPose
from chess_robot.hardware import DualArmHardware
from chess_robot.precision import DEFAULT_TARGETS, plan_visits
from chess_robot.protocol import Action
from chess_robot.transport import MockGatewayTransport

CONFIG = RobotConfig()
# Seen in a simulated game: link 3 lies across link 1.
FOLDED = JointPose(34.9, 105.9, 140.2)
# Link 3 across the parked arm's first link.
OVER_PARKED = JointPose(40.2, 14.6, 32.4)


def margin(arm: ArmId, *poses: JointPose) -> float:
    return float(ArmClearance(CONFIG.arm(arm)).margin([_angles(p) for p in poses]).min())


def driven_path(hardware: DualArmHardware, arm: ArmId) -> list[JointPose]:
    """Every pose the arm passes through, as the firmware interpolates it."""
    path = [hardware._home_pose(arm)]
    for command in hardware.transport.commands:
        if command.arm is not arm or "p" not in command.payload:
            continue
        points = command.payload["p"]
        for point in [points] if command.action is Action.PARK else points:
            start, end = _angles(path[-1]), np.array(point[:3])
            count = max(1, int(np.abs(end - start).max()))
            path += [
                JointPose(*(start + (end - start) * i / count)) for i in range(1, count + 1)
            ]
    return path


class ClearanceTests(unittest.TestCase):
    def test_rest_is_clear_and_known_collisions_are_not(self) -> None:
        planner = ArmPathPlanner(CONFIG.white_arm)
        for arm in ArmId:
            self.assertGreater(margin(arm, planner.home), 0)
            self.assertLess(margin(arm, FOLDED), 0)
            self.assertLess(margin(arm, OVER_PARKED), 0)

    def test_both_arms_see_the_same_mirrored_space(self) -> None:
        poses = [JointPose(s, e, w) for s in (-60, 0, 50) for e in (15, 80) for w in (20, 140)]
        white, black = (
            ArmClearance(CONFIG.arm(arm)).margin([_angles(p) for p in poses]) for arm in ArmId
        )
        np.testing.assert_allclose(white, black, atol=1e-6)

    def test_every_square_and_rack_slot_can_be_reached_without_contact(self) -> None:
        layout = BoardLayout(CONFIG)
        for arm in ArmId:
            planner = ArmPathPlanner(CONFIG.arm(arm))
            for name, point in layout.all_required_locations(arm).items():
                if name.startswith("park"):
                    continue
                _, allowed = planner._postures(point)
                self.assertTrue(allowed.any(), f"{arm.value} {name}")

    def test_transit_goes_around_when_the_direct_move_would_touch(self) -> None:
        planner = ArmPathPlanner(CONFIG.white_arm)
        for a, b in (
            (JointPose(65, 80, 5), JointPose(-40, 5, 20)),
            (JointPose(80, 35, 5), JointPose(-40, 5, 95)),
        ):
            self.assertFalse(planner.is_clear(a, b))
            stops = [a, *planner.transit(a, b), b]
            self.assertTrue(all(planner.is_clear(p, q) for p, q in zip(stops, stops[1:])))

    def test_real_commands_never_bring_the_links_together(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config = RobotConfig(journal_path=Path(tmp) / "j.jsonl")
            hardware = DualArmHardware(config, MockGatewayTransport())
            slots = ("dead:WHITE:0", "dead:WHITE:15", "dead:BLACK:0", "dead:BLACK:15")
            for arm in ArmId:
                for square in ("a1", "e1", "h1", "d4", "a8", "e8", "h8"):
                    hardware.transfer(arm, f"board:{square}", "board:f1")
                for slot in slots[:2] if arm is ArmId.WHITE else slots[2:]:
                    hardware.transfer(arm, "board:e4", slot)
                self.assertGreater(margin(arm, *driven_path(hardware, arm)), -0.5)

    def test_precision_test_moves_are_clear(self) -> None:
        for arm in ArmId:
            for visit in plan_visits(CONFIG, arm, DEFAULT_TARGETS, 2):
                self.assertGreaterEqual(margin(arm, visit.approach_pose, visit.pose), 0)
