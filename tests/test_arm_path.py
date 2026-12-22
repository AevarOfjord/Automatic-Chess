from __future__ import annotations

import math
import re
import tempfile
import unittest
from pathlib import Path

import chess

from chess_robot.arm_path import (
    PATH_TOLERANCE_MM,
    ArmPathError,
    ArmPathPlanner,
    distance_to_segment,
    interpolate_joints,
    largest_joint_change,
)
from chess_robot.config import ArmId, RobotConfig
from chess_robot.game import GameManager
from chess_robot.geometry import BoardLayout, JointPose, Point, ScaraKinematics
from chess_robot.hardware import DualArmHardware
from chess_robot.protocol import Action
from chess_robot.trajectory import PuckModel
from chess_robot.transport import MockGatewayTransport
from chess_robot.visual_simulator import (
    ARM_SLEW_DPS,
    VisualChessRobotSimulator,
    VisualOptions,
)

CONFIG = RobotConfig()


def sweep(arm: ArmId, poses: list[JointPose]) -> list[Point]:
    """Where the magnet really goes when the firmware runs these waypoints."""
    kinematics = ScaraKinematics(CONFIG.arm(arm))
    tools = [kinematics.forward(poses[0])[-1]]
    for a, b in zip(poses, poses[1:]):
        steps = max(1, math.ceil(largest_joint_change(a, b) / 0.5))
        tools += [
            kinematics.forward(interpolate_joints(a, b, i / steps))[-1]
            for i in range(1, steps + 1)
        ]
    return tools


class ArmPathTests(unittest.TestCase):
    def test_long_carries_stay_on_the_line(self) -> None:
        layout = BoardLayout(CONFIG)
        # d1-h5 and d6-a3 used to swing 50-120 mm off the line, through other pieces.
        for arm, start, end in (
            (ArmId.WHITE, "d1", "h5"),
            (ArmId.BLACK, "d6", "a3"),
            (ArmId.WHITE, "a1", "h8"),
            (ArmId.BLACK, "a4", "h4"),
        ):
            with self.subTest(arm=arm, move=start + end):
                a, b = layout.square(start), layout.square(end)
                path = ArmPathPlanner(CONFIG.arm(arm)).plan([a, b])
                tools = sweep(arm, list(path.poses))
                self.assertLess(max(distance_to_segment(t, a, b) for t in tools), PATH_TOLERANCE_MM + 0.1)
                self.assertLess(math.hypot(tools[-1].x_mm - b.x_mm, tools[-1].y_mm - b.y_mm), 0.01)
                self.assertLess(math.hypot(tools[0].x_mm - a.x_mm, tools[0].y_mm - a.y_mm), 0.01)

    def test_detour_is_followed_not_cut(self) -> None:
        corner = Point(100.0, 100.0)
        route = [Point(0.0, 0.0), corner, Point(5.0, 0.0)]
        path = ArmPathPlanner(CONFIG.arm(ArmId.WHITE)).plan(route)
        tools = sweep(ArmId.WHITE, list(path.poses))
        self.assertLess(
            min(math.hypot(t.x_mm - corner.x_mm, t.y_mm - corner.y_mm) for t in tools), 10.0
        )

    def test_route_out_of_reach_is_refused(self) -> None:
        with self.assertRaises(ArmPathError):
            ArmPathPlanner(CONFIG.arm(ArmId.WHITE)).plan([Point(0.0, 0.0), Point(0.0, 400.0)])


class CarryClearanceTests(unittest.TestCase):
    def test_commands_sent_to_the_arms_never_sweep_through_a_piece(self) -> None:
        """Replay the wire commands of a real game as the firmware would execute them."""
        with tempfile.TemporaryDirectory() as tmp:
            config = RobotConfig(journal_path=Path(tmp) / "j.jsonl")
            transport = MockGatewayTransport()
            hardware = DualArmHardware(config=config, transport=transport)
            manager = GameManager(config=config, hardware=hardware, use_random_players=True, seed=4)
            layout = BoardLayout(config)
            contact_mm = PuckModel().puck_diameter_mm
            manager.initialize()
            carries = 0
            try:
                for _ in range(40):
                    move = manager.select_executable_move()
                    plan = manager.move_planner.plan(manager.board, manager.inventory, move)
                    state = manager.inventory.clone()
                    transport.commands.clear()
                    manager.execute_move(move)
                    transfers = iter(plan.transfers)
                    carry: list[JointPose] | None = None
                    pose = JointPose(-45.0, 0.0, 90.0)
                    for command in transport.commands:
                        if command.action is Action.EXECUTE_TRAJECTORY:
                            for point in command.payload["p"]:
                                pose = JointPose(*point[:3])
                                if carry is not None:
                                    carry.append(pose)
                        elif command.action is Action.SET_MAGNET and command.payload["on"]:
                            carry = [pose]
                        elif command.action is Action.SET_MAGNET:
                            transfer = next(transfers)
                            others = [
                                layout.location(place)
                                for token, place in state.locations.items()
                                if token != transfer.token_id
                            ]
                            assert carry is not None
                            closest = min(
                                math.hypot(t.x_mm - o.x_mm, t.y_mm - o.y_mm)
                                for t in sweep(transfer.arm, carry)
                                for o in others
                            )
                            self.assertGreater(closest, contact_mm, f"{transfer}")
                            state.move(transfer.token_id, transfer.destination)
                            carry = None
                            carries += 1
                self.assertGreaterEqual(carries, 40)
            finally:
                manager.close()

    def test_unfollowable_plan_is_not_executable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config = RobotConfig(journal_path=Path(tmp) / "j.jsonl")
            manager = GameManager(config=config, use_random_players=True, seed=1)
            try:
                plan = manager.move_planner.plan(
                    manager.board, manager.inventory, chess.Move.from_uci("e2e4")
                )
                self.assertTrue(manager.plan_is_pathable(plan))

                def refuse(_points):
                    raise ArmPathError("no smooth motion")

                for arm in ArmId:
                    manager.path_planner.arm_planners[arm].plan = refuse  # type: ignore[method-assign]
                self.assertFalse(manager.plan_is_pathable(plan))
            finally:
                manager.close()


class TwinMotionTests(unittest.TestCase):
    def test_twin_tool_always_comes_from_the_joints(self) -> None:
        simulator = VisualChessRobotSimulator(options=VisualOptions(seed=2))
        carried = 0
        try:
            for _ in range(3000):
                simulator.tick(0.02)
                for arm_id, arm in simulator.arms.items():
                    tool = simulator.forward_kinematics(arm_id, arm.pose)[-1]
                    self.assertAlmostEqual(tool.x_mm, arm.tool.x_mm, places=6)
                    self.assertAlmostEqual(tool.y_mm, arm.tool.y_mm, places=6)
                    carried += arm.held_token_id is not None
                if simulator.stats.completed_transfers >= 4:
                    break
            self.assertGreater(carried, 0)
            self.assertGreaterEqual(simulator.stats.completed_transfers, 4)
        finally:
            simulator.close()

    def test_twin_slew_matches_the_firmware(self) -> None:
        sketch = Path(__file__).resolve().parents[1] / "firmware/esp32_arm_receiver/esp32_arm_receiver.ino"
        match = re.search(r"SLEW_MAX_DPS = ([\d.]+)f", sketch.read_text(encoding="utf-8"))
        assert match is not None
        self.assertEqual(float(match.group(1)), ARM_SLEW_DPS)


if __name__ == "__main__":
    unittest.main()
