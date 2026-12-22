"""A table with 32 simulated pieces, moved by the real arm sketch.

The PC program talks to two copies of the compiled arm firmware. Their servo pulses
are turned back into joint angles, and the magnet drags whatever piece is under it.
Nothing here knows chess or the plan, so a piece ends up in the right place only if
planner, protocol and firmware agree. It does not model servo error, play or friction.
"""

from __future__ import annotations

import math
import re
import shutil
import subprocess
from pathlib import Path

import chess

from chess_robot.clearance import ArmClearance
from chess_robot.config import ArmId, RobotConfig
from chess_robot.geometry import BoardLayout, JointPose, Point, ScaraKinematics
from chess_robot.inventory import PhysicalInventory
from chess_robot.protocol import ArmCommand, ArmResponse, Status
from chess_robot.transport import GatewayTransport
from chess_robot.vision import BoardVision

HOST = Path(__file__).resolve().parent / "firmware_host"
SKETCH = HOST.parent.parent / "firmware/esp32_arm_receiver/esp32_arm_receiver.ino"
COMPILER = shutil.which("g++") or shutil.which("clang++")
SERVO_PINS = {13: 0, 25: 1, 26: 2}
MAGNET, RAIL, ESTOP, SENSOR = 23, 27, 32, 33
PUCK_MM = 30.0
GRAB_MM = 4.0
STEP_MS = 20


def compile_arm(arm: ArmId, folder: str) -> str:
    binary = str(Path(folder) / f"arm_{arm.value.lower()}")
    subprocess.run(
        [COMPILER, "-O1", "-std=c++17", f'-DARM_ID="{arm.value}"', "-I", str(HOST),
         str(HOST / "arm_host.cpp"), "-o", binary],
        check=True, capture_output=True, text=True,
    )
    return binary


def joint_calibration() -> list[tuple[float, float, float]]:
    """(midUs, midDeg, signed us per degree) for each joint, read from the sketch."""
    table = SKETCH.read_text(encoding="utf-8").split("jointCal[3] = {")[1].split("};")[0]
    rows = re.findall(r"\{(\d+),\s*([-\d.]+)f,\s*([\d.]+)f,\s*([+-]1),", table)
    assert len(rows) == 3
    return [(float(us), float(deg), float(slope) * int(sign)) for us, deg, slope, sign in rows]


class Table:
    """Where the pieces really are."""

    def __init__(self, config: RobotConfig) -> None:
        self.layout = BoardLayout(config)
        self.pieces: dict[str, Point] = {}
        self.closest_mm = math.inf
        self.place(PhysicalInventory())

    def place(self, inventory: PhysicalInventory) -> None:
        self.pieces = {t: self.layout.location(where) for t, where in inventory.locations.items()}

    def nearest(self, point: Point, ignore: str | None = None) -> tuple[float, str]:
        return min(
            (math.hypot(p.x_mm - point.x_mm, p.y_mm - point.y_mm), token)
            for token, p in self.pieces.items()
            if token != ignore
        )

    def drag(self, token: str, to: Point) -> None:
        self.pieces[token] = to
        self.closest_mm = min(self.closest_mm, self.nearest(to, token)[0])

    def worst_error_mm(self, inventory: PhysicalInventory) -> float:
        return max(
            math.hypot(p.x_mm - goal.x_mm, p.y_mm - goal.y_mm)
            for token, p in self.pieces.items()
            for goal in [self.layout.location(inventory.location_of(token))]
        )


class SimulatedArm:
    def __init__(self, arm: ArmId, binary: str, table: Table, config: RobotConfig) -> None:
        self.table = table
        self.kinematics = ScaraKinematics(config.arm(arm))
        self.calibration = joint_calibration()
        self.process = subprocess.Popen(
            [binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
        )
        self.joints = [-45.0, 0.0, 90.0]
        self.magnet = False
        self.held: str | None = None
        self.path: list[tuple[float, ...]] = []  # joint angles at every moment of motion
        self.clearance = ArmClearance(config.arm(arm))
        self.replies: list[ArmResponse] = []
        self.misses = 0
        self.let_go_when_moving = False
        self.play(f"pin {ESTOP} 0", f"pin {SENSOR} 1", "boot", "run 100")

    @property
    def tool(self) -> Point:
        return self.kinematics.forward(JointPose(*self.joints))[-1]

    def play(self, *lines: str) -> None:
        self.process.stdin.write("\n".join([*lines, "sync", ""]))
        self.process.stdin.flush()
        moved_at = None
        for line in iter(self.process.stdout.readline, "sync\n"):
            if not line[:1].isdigit():
                continue
            when, kind, rest = line.split(" ", 2)
            if moved_at not in (None, when):
                self._follow()
                moved_at = None
            if kind == "servo":
                pin, us = rest.split()
                mid_us, mid_deg, slope = self.calibration[SERVO_PINS[int(pin)]]
                self.joints[SERVO_PINS[int(pin)]] = mid_deg + (int(us) - mid_us) / slope
                moved_at = when
            elif kind == "status":
                self.replies.append(ArmResponse.from_wire(rest))
            elif kind == "pin" and rest.startswith(f"{MAGNET} "):
                self._switch_magnet(rest.strip().endswith("1"))
        if moved_at is not None:
            self._follow()

    def _switch_magnet(self, on: bool) -> None:
        self.magnet, self.held = on, None
        if on and self.misses:
            self.misses -= 1
        elif on:
            distance, token = self.table.nearest(self.tool)
            self.held = token if distance <= GRAB_MM else None

    @property
    def closest_links_mm(self) -> float:
        """Least room beyond the safety margin so far, to itself and the parked arm."""
        return float(self.clearance.margin(self.path).min())

    def _follow(self) -> None:
        self.path.append(tuple(self.joints))
        if self.held and self.let_go_when_moving:
            self.held, self.let_go_when_moving = None, False
        if self.held:
            self.table.drag(self.held, self.tool)

    def step(self) -> None:
        # The infrared sensor sees a puck under the magnet, held or not.
        seen = self.table.nearest(self.tool)[0] <= GRAB_MM and not (self.magnet and not self.held)
        self.play(f"pin {SENSOR} {0 if seen else 1}", f"run {STEP_MS}")

    def close(self) -> None:
        self.process.stdin.close()
        self.process.wait(timeout=10)
        self.process.stdout.close()


class FirmwareTransport(GatewayTransport):
    """Delivers commands to the two simulated arms, in simulated time."""

    def __init__(self, arms: dict[ArmId, SimulatedArm]) -> None:
        self.arms = arms
        self.lose_replies = 0
        self.before_step = lambda command: None

    def exchange(self, command: ArmCommand, timeout_s: float) -> ArmResponse:
        arm = self.arms[command.arm]
        arm.replies.clear()
        arm.play("send " + command.to_wire().decode().strip())
        for _ in range(int(timeout_s * 1000 / STEP_MS)):
            self.before_step(command)
            arm.step()
            for reply in arm.replies:
                if reply.command_id == command.command_id and reply.status in {
                    Status.DONE, Status.FAULT
                }:
                    if self.lose_replies:
                        self.lose_replies -= 1
                        return ArmResponse(command.command_id, command.arm, Status.FAULT, "timeout")
                    return reply
        return ArmResponse(command.command_id, command.arm, Status.FAULT, "gateway timeout")


class TableCamera(BoardVision):
    """Sees which squares really have a piece near their centre."""

    def __init__(self, table: Table) -> None:
        super().__init__(use_mock=True)
        self.table = table

    def verify_expected(self, board, inventory=None) -> bool:
        actual = {
            name
            for name in chess.SQUARE_NAMES
            if self.table.nearest(self.table.layout.square(name))[0] < 15.0
        }
        expected = {chess.square_name(square) for square in board.piece_map()}
        self.last_missing, self.last_extra = expected - actual, actual - expected
        return actual == expected
