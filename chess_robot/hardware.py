from __future__ import annotations

import threading
from collections.abc import Callable

from .arm_path import ArmPath, ArmPathError
from .config import ArmId, RobotConfig
from .geometry import BoardLayout, JointPose, Point, ScaraKinematics
from .inventory import PhysicalInventory
from .logging_config import get_logger
from .protocol import Action, ArmCommand, ArmResponse, CommandJournal, Status
from .trajectory import PuckTrajectoryPlanner, TrajectoryPlanningError
from .transport import GatewayTransport, MockGatewayTransport, SerialGatewayTransport

log = get_logger("hardware")


# Fault detail the arm firmware sends when it has no idea where the arm is.
POSITION_UNKNOWN = "position unknown"


class MotionFault(RuntimeError):
    pass


class PositionUnknownFault(MotionFault):
    """The arm lost servo power, so it must be confirmed at rest before it moves."""


class DualArmHardware:
    """Collision-serialized PC motion controller for both planar 3R mechanisms."""

    def __init__(
        self,
        config: RobotConfig | None = None,
        transport: GatewayTransport | None = None,
        use_mock: bool = True,
        allow_force_path: bool = False,
        installed_arms: tuple[ArmId, ...] = tuple(ArmId),
        confirm_at_rest: Callable[[ArmId], bool] | None = None,
    ) -> None:
        self.config = config or RobotConfig()
        self.layout = BoardLayout(self.config)
        self.transport = transport or (
            MockGatewayTransport()
            if use_mock
            else SerialGatewayTransport(self.config.serial_port, self.config.serial_baudrate)
        )
        self.allow_force_path = allow_force_path
        # Arms that physically exist. Bring-up of the first arm must not wait for
        # a second one that has not been built.
        self.installed_arms = installed_arms
        self.confirm_at_rest = confirm_at_rest
        self.journal = CommandJournal(self.config.journal_path)
        self.workspace_lock = threading.Lock()
        self.last_pose: dict[ArmId, JointPose | None] = {ArmId.WHITE: None, ArmId.BLACK: None}
        self.parked: dict[ArmId, bool] = {ArmId.WHITE: False, ArmId.BLACK: False}
        self.trajectory_planner = PuckTrajectoryPlanner(self.config, self.layout)

    def _send(self, command: ArmCommand, *, retry: bool = True) -> ArmResponse:
        attempts = 1 + max(0, self.config.command_retries) if retry else 1
        last_error = "no attempts executed"
        for attempt in range(attempts):
            # A retry keeps the same command id. If only the DONE reply was lost, the
            # arm recognises the id and confirms instead of driving the move again.
            self.journal.record("command", command)
            response = self.transport.exchange(command, self.config.response_timeout_s)
            self.journal.record("response", response)
            if response.status is Status.DONE:
                return response
            last_error = (
                f"{command.arm.value} {command.action.value} failed: "
                f"{response.detail or response.status.value}"
            )
            log.warning("command failed (attempt %s/%s): %s", attempt + 1, attempts, last_error)
            if response.detail == POSITION_UNKNOWN:
                raise PositionUnknownFault(f"{last_error}; home the arm first")
            # Retry transient gateway timeouts only; permanent faults fail immediately.
            if "timeout" not in (response.detail or "").lower():
                break
        raise MotionFault(last_error)

    def _pose(self, arm: ArmId, location: str) -> JointPose:
        return self._pose_for_point(arm, self.layout.location(location), location)

    def _pose_for_point(self, arm: ArmId, point: Point, label: str = "waypoint") -> JointPose:
        result = ScaraKinematics(self.config.arm(arm)).inverse(point, self.last_pose[arm])
        if not result.reachable or result.pose is None:
            raise MotionFault(f"{arm.value} cannot reach {label}: {result.reason}")
        return result.pose

    def _home_pose(self, arm: ArmId) -> JointPose:
        cfg = self.config.arm(arm)
        return JointPose(cfg.home_shoulder_deg, cfg.home_elbow_deg, cfg.home_wrist_deg)

    def _trajectory(
        self, arm: ArmId, points: list[tuple[JointPose, float]], *, speed_dps: int
    ) -> ArmResponse | None:
        # Compact waypoint arrays keep each command inside the conservative ESP-NOW payload limit.
        # Firmware accepts at most 3 waypoints of 6 fields each under the 240-byte cap.
        response = None
        for index in range(0, len(points), 3):
            chunk = points[index : index + 3]
            payload = {"p": [pose.as_wire(z, speed_dps) for pose, z in chunk]}
            response = self._send(ArmCommand(arm, Action.EXECUTE_TRAJECTORY, payload))
            self.last_pose[arm] = chunk[-1][0]
            self.parked[arm] = False
        return response

    def _set_magnet(self, arm: ArmId, *, on: bool, settle_s: float) -> ArmResponse:
        """Switch the magnet and wait for its on-arm settle period.

        The controller keeps the arm stationary and only returns DONE after
        the requested time. This is safer than a PC-side sleep: a delayed USB
        packet cannot accidentally shorten the pickup or release dwell.
        """
        settle_ms = max(0, min(3_000, round(settle_s * 1_000)))
        return self._send(
            ArmCommand(arm, Action.SET_MAGNET, {"on": on, "settle_ms": settle_ms})
        )

    def _is_near_park(self, arm: ArmId) -> bool:
        if self.parked[arm]:
            return True
        pose = self.last_pose[arm]
        if pose is None:
            return False
        park_pose = self._home_pose(arm)
        return pose.joint_distance(park_pose) < 2.0

    def ensure_parked(self, arm: ArmId) -> None:
        """Park an arm if it is not already near its park pose."""
        if arm not in self.installed_arms:
            return
        if not self._is_near_park(arm):
            self.park(arm)

    def _plan_path_points(
        self,
        arm: ArmId,
        source: str,
        destination: str,
        inventory: PhysicalInventory | None,
        token_id: str | None,
    ) -> list[Point]:
        if inventory is None or token_id is None:
            return [self.layout.location(source), self.layout.location(destination)]
        try:
            return self.trajectory_planner.plan_transfer_with_detours(
                inventory, token_id, source, destination, arm
            ).points
        except TrajectoryPlanningError as direct_error:
            # Optional chess-logic mode only. Mock and real hardware otherwise
            # fail the same way: no collision-free planar corridor means fault.
            if self.allow_force_path:
                log.warning(
                    "force-path %s -> %s (no clear XY corridor; %s)",
                    source,
                    destination,
                    direct_error,
                )
                return [self.layout.location(source), self.layout.location(destination)]
            raise direct_error

    def home(self, arm: ArmId) -> None:
        """Home an arm, asking the operator to confirm its pose if it lost power.

        Hobby servos cannot report where they are, and they jump to their target
        at full speed when powered. Only a person can say the arm is at rest.
        """
        self._return_to_rest(arm)
        try:
            self._send(ArmCommand(arm, Action.HOME))
        except PositionUnknownFault as exc:
            if self.confirm_at_rest is None or not self.confirm_at_rest(arm):
                raise MotionFault(
                    f"{arm.value} was not confirmed at its rest pose, so it stays unpowered"
                ) from exc
            # Never resent: after a timeout the arm may have been moved again.
            self._send(ArmCommand(arm, Action.HOME, {"at_rest": True}), retry=False)
        self.last_pose[arm] = None
        self.parked[arm] = False

    def home_all(self) -> None:
        for arm in self.installed_arms:
            self.home(arm)
        self.park_all()

    def park(self, arm: ArmId) -> ArmResponse:
        cfg = self.config.arm(arm)
        pose = self._home_pose(arm)
        self._return_to_rest(arm)
        payload = {"p": pose.as_wire(cfg.fixed_tool_z_mm, self.config.travel_speed_dps)}
        response = self._send(ArmCommand(arm, Action.PARK, payload))
        self.last_pose[arm] = pose
        self.parked[arm] = True
        return response

    def _stops_between(self, arm: ArmId, start: JointPose, end: JointPose) -> list[JointPose]:
        """Stops that keep the arm's links apart on the way between two poses."""
        try:
            return list(self.trajectory_planner.arm_planners[arm].transit(start, end))
        except ArmPathError as exc:
            raise MotionFault(f"{arm.value} would touch itself or the parked arm: {exc}") from exc

    def _return_to_rest(self, arm: ArmId) -> None:
        """Drive the detour, if the direct way to rest is not clear.

        HOME and PARK go straight to rest. Nothing happens here when the arm does
        not know where it is: it is unpowered then and will be placed by hand.
        """
        pose = self.last_pose[arm]
        if pose is None:
            try:
                telemetry = self.status(arm).telemetry
            except MotionFault:
                return
            angles = telemetry.get("deg")
            if telemetry.get("homed") is not True or not isinstance(angles, list):
                return
            pose = JointPose(*(float(angle) for angle in angles))
        stops = self._stops_between(arm, pose, self._home_pose(arm))
        if stops:
            z_mm = self.config.arm(arm).fixed_tool_z_mm
            self._trajectory(
                arm, [(stop, z_mm) for stop in stops], speed_dps=self.config.travel_speed_dps
            )

    def park_all(self) -> None:
        for arm in self.installed_arms:
            self.park(arm)

    def stop_all(self) -> None:
        for arm in self.installed_arms:
            try:
                self._send(ArmCommand(arm, Action.STOP))
            except MotionFault:
                pass
            self.parked[arm] = False

    def status(self, arm: ArmId) -> ArmResponse:
        """Round-trip a STATUS request; raises MotionFault if the arm is silent.

        Used by the ``status``/bring-up CLI to confirm the gateway and arm
        ESP32s are actually responding before any motion is trusted.
        """
        return self._send(ArmCommand(arm, Action.STATUS))

    def set_magnet(self, arm: ArmId, *, on: bool, settle_s: float | None = None) -> ArmResponse:
        """Supervised magnet toggle for bring-up (defaults to configured settle)."""
        if settle_s is None:
            settle_s = (
                self.config.magnet_pickup_settle_s if on else self.config.magnet_release_settle_s
            )
        return self._set_magnet(arm, on=on, settle_s=settle_s)

    def _check_joint_limits(self, arm: ArmId, pose: JointPose) -> None:
        cfg = self.config.arm(arm)
        for value, limits, name in (
            (pose.shoulder_deg, cfg.shoulder_limits_deg, "shoulder"),
            (pose.elbow_deg, cfg.elbow_limits_deg, "elbow"),
            (pose.wrist_deg, cfg.wrist_limits_deg, "wrist"),
        ):
            if not limits[0] <= value <= limits[1]:
                raise MotionFault(
                    f"{arm.value} {name} target {value:.1f}° outside limit "
                    f"[{limits[0]:.0f}, {limits[1]:.0f}]"
                )

    def move_to_pose(self, arm: ArmId, pose: JointPose) -> None:
        """Move one arm to an explicit joint pose (keep-out: park the other first)."""
        cfg = self.config.arm(arm)
        self._check_joint_limits(arm, pose)
        with self.workspace_lock:
            self.ensure_parked(arm.opposite)
            start = self.last_pose[arm] or self._home_pose(arm)
            route = [*self._stops_between(arm, start, pose), pose]
            # Supervised moves (jog, precision test) use the calmer carrying speed.
            self._trajectory(
                arm,
                [(stop, cfg.fixed_tool_z_mm) for stop in route],
                speed_dps=self.config.carry_speed_dps,
            )

    def _reported_pose(self, arm: ArmId) -> JointPose:
        """Ask the arm for its joint angles (each CLI command starts without a pose)."""
        telemetry = self.status(arm).telemetry
        if telemetry.get("homed") is False:
            raise MotionFault(f"{arm.value} position is unknown; home the arm first")
        angles = telemetry.get("deg")
        if isinstance(angles, list) and len(angles) == 3:
            return JointPose(*(float(angle) for angle in angles))
        log.warning("%s did not report joint angles; assuming it is at home", arm.value)
        return self._home_pose(arm)

    def jog_joint(self, arm: ArmId, joint: str, delta_deg: float) -> JointPose:
        """Nudge a single joint by ``delta_deg`` from where the arm is now."""
        base = self.last_pose[arm] or self._reported_pose(arm)
        angles = {
            "shoulder": base.shoulder_deg,
            "elbow": base.elbow_deg,
            "wrist": base.wrist_deg,
        }
        if joint not in angles:
            raise ValueError(f"joint must be shoulder/elbow/wrist, got {joint!r}")
        angles[joint] += delta_deg
        target = JointPose(angles["shoulder"], angles["elbow"], angles["wrist"])
        self.last_pose[arm] = base
        self.move_to_pose(arm, target)
        return target

    def transfer(
        self,
        arm: ArmId,
        source: str,
        destination: str,
        *,
        inventory: PhysicalInventory | None = None,
        token_id: str | None = None,
    ) -> None:
        cfg = self.config.arm(arm)
        park_pose = self._home_pose(arm)
        try:
            path_points = self._plan_path_points(arm, source, destination, inventory, token_id)
            # The pickup pose comes from the carry plan: it is the posture from which
            # the arm can reach the destination without letting go or switching over.
            arm_path = self.trajectory_planner.plan_arm_path(arm, path_points)
        except TrajectoryPlanningError as exc:
            raise MotionFault(f"{arm.value} cannot plan carry {source}->{destination}: {exc}") from exc
        with self.workspace_lock:
            # Keep-out policy: only one arm may work the table; park the opposite arm first.
            log.debug("transfer %s %s -> %s token=%s", arm.value, source, destination, token_id)
            self.ensure_parked(arm.opposite)
            self._pick_up(arm, park_pose, arm_path, source)
            arrived = self._trajectory(
                arm,
                [(pose, cfg.fixed_tool_z_mm) for pose in arm_path.carry],
                speed_dps=self.config.carry_speed_dps,
            )
            if self._sensor_says(arrived, False) and self._sensor_says(self.status(arm), False):
                raise MotionFault(
                    f"{arm.value} dropped the piece between {source} and {destination}"
                )
            self._set_magnet(
                arm,
                on=False,
                settle_s=self.config.magnet_release_settle_s,
            )
            # At rest the magnet is off the table, so nothing may be under it.
            if self._sensor_says(self.park(arm), True) and self._sensor_says(
                self.status(arm), True
            ):
                raise MotionFault(
                    f"{arm.value} still senses a piece at rest: it did not let go at "
                    f"{destination}, or its pickup sensor is stuck"
                )

    def _sensor_says(self, response: ArmResponse | None, holding: bool) -> bool:
        """True only if a fitted sensor reported exactly this; silence proves nothing."""
        return (
            self.config.pickup_sensor
            and response is not None
            and response.telemetry.get("pickup") is holding
        )

    def _pick_up(self, arm: ArmId, rest: JointPose, arm_path: ArmPath, source: str) -> None:
        """Fetch the piece at ``source``, approaching it again if the magnet misses."""
        z_mm = self.config.arm(arm).fixed_tool_z_mm
        for attempt in range(1, self.config.pickup_attempts + 1):
            # Every approach starts from rest: arriving anew takes up the servo play
            # again, which a second try from the same spot would not.
            back = reversed(arm_path.approach) if attempt > 1 else ()
            route = (*back, rest, *arm_path.approach, arm_path.pickup)
            self._trajectory(
                arm,
                [(pose, z_mm) for pose in route],
                speed_dps=self.config.travel_speed_dps,
            )
            response = self._set_magnet(
                arm, on=True, settle_s=self.config.magnet_pickup_settle_s
            )
            if not self._sensor_says(response, False):
                return
            log.warning("%s missed the piece at %s (try %s)", arm.value, source, attempt)
            self._set_magnet(arm, on=False, settle_s=self.config.magnet_release_settle_s)
        raise MotionFault(
            f"{arm.value} pickup sensor did not detect a piece at {source} "
            f"in {self.config.pickup_attempts} tries"
        )

    def close(self) -> None:
        self.transport.close()
