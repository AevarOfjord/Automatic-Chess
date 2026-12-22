"""Continuous joint-space carries for the redundant planar 3R arms.

A collision-free puck route is a polyline in table millimetres, but the arm
controllers only accept joint waypoints and interpolate between them in joint
space. This module turns the polyline into joint waypoints such that the
*interpolated* motion stays on the line, and the arm never switches posture
while it is holding a piece. Every motion also keeps the arm's own links apart
and clear of the parked arm (``clearance.py``), including the way from rest to
the pickup and back.

``interpolate_joints`` is the reference for the firmware's motion between two
waypoints: every joint covers the same fraction of its travel at the same time.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .clearance import ArmClearance
from .config import ArmConfig
from .geometry import JointPose, Point, ScaraKinematics

SAMPLE_MM = 10.0
PHI_STEP_DEG = 1.0
MAX_PHI_CHANGE_DEG = 8
MAX_JOINT_CHANGE_DEG = 12.0
# Largest distance the magnet may stray from the planned line between waypoints.
PATH_TOLERANCE_MM = 1.0
_CHECK_STEP_DEG = 1.0
# Largest joint step between checks of the space around the arm.
_CLEARANCE_STEP_DEG = 2.0
# Spacing of the poses tried as a stop on the way when the direct move would touch.
_VIA_STEP_DEG = 15.0


class ArmPathError(RuntimeError):
    """The arm cannot follow a route without leaving its range or switching posture."""


@dataclass(frozen=True)
class ArmPath:
    """Joint waypoints for one carry, including the pickup pose at index 0.

    ``approach`` and ``retreat`` are stops to make between rest and the pickup, and
    between the last pose and rest. They are empty when the direct move is safe.
    """

    poses: tuple[JointPose, ...]
    approach: tuple[JointPose, ...] = ()
    retreat: tuple[JointPose, ...] = ()

    @property
    def pickup(self) -> JointPose:
        return self.poses[0]

    @property
    def carry(self) -> tuple[JointPose, ...]:
        return self.poses[1:]


def largest_joint_change(a: JointPose, b: JointPose) -> float:
    return max(
        abs(a.shoulder_deg - b.shoulder_deg),
        abs(a.elbow_deg - b.elbow_deg),
        abs(a.wrist_deg - b.wrist_deg),
    )


def interpolate_joints(a: JointPose, b: JointPose, fraction: float) -> JointPose:
    """Coordinated joint motion: all joints start and finish together."""
    return JointPose(
        a.shoulder_deg + (b.shoulder_deg - a.shoulder_deg) * fraction,
        a.elbow_deg + (b.elbow_deg - a.elbow_deg) * fraction,
        a.wrist_deg + (b.wrist_deg - a.wrist_deg) * fraction,
    )


def distance_to_segment(point: Point, a: Point, b: Point) -> float:
    dx, dy = b.x_mm - a.x_mm, b.y_mm - a.y_mm
    length_squared = dx * dx + dy * dy
    t = 0.0
    if length_squared:
        t = ((point.x_mm - a.x_mm) * dx + (point.y_mm - a.y_mm) * dy) / length_squared
        t = max(0.0, min(1.0, t))
    return math.hypot(point.x_mm - a.x_mm - t * dx, point.y_mm - a.y_mm - t * dy)


def _angles(pose: JointPose) -> np.ndarray:
    return np.array([pose.shoulder_deg, pose.elbow_deg, pose.wrist_deg])


class ArmPathPlanner:
    """Plans posture-continuous joint waypoints along a fixed-height XY route."""

    def __init__(self, config: ArmConfig) -> None:
        self.config = config
        self.kinematics = ScaraKinematics(config)
        self.clearance = ArmClearance(config)
        self.home = JointPose(
            config.home_shoulder_deg, config.home_elbow_deg, config.home_wrist_deg
        )
        self._vias = self._via_poses()
        self._phi = np.radians(np.arange(-180.0, 180.0, PHI_STEP_DEG))

    def plan(self, points: list[Point]) -> ArmPath:
        samples = self._sample(points)
        poses = tuple(self._thin(samples, self._continuous_poses(samples)))
        return ArmPath(
            poses,
            approach=self.transit(self.home, poses[0]),
            retreat=self.transit(poses[-1], self.home),
        )

    def pose_with_room(self, point: Point, slack_deg: float) -> JointPose | None:
        """A pose for ``point`` whose joints can all turn ``slack_deg`` either way together."""
        joints, allowed = self._postures(point)
        cfg = self.config
        limits = np.array(
            [cfg.shoulder_limits_deg, cfg.elbow_limits_deg, cfg.wrist_limits_deg], dtype=float
        )
        headroom = np.minimum(joints - limits[:, 0], limits[:, 1] - joints).min(axis=1)
        allowed = allowed & (headroom >= slack_deg)
        for turn in (-slack_deg, slack_deg):
            allowed &= self.clearance.margin(joints + turn) >= 0.0
        if not allowed.any():
            return None
        best = joints[int(np.where(allowed, headroom, -np.inf).argmax())]
        return JointPose(*(float(value) for value in best))

    def is_clear(self, a: JointPose, b: JointPose) -> bool:
        """True if the arm can move straight from ``a`` to ``b`` without touching anything."""
        return bool(self._legs_clear(_angles(a)[None, :], _angles(b)[None, :])[0])

    def transit(self, a: JointPose, b: JointPose) -> tuple[JointPose, ...]:
        """Stops between two poses so that an empty arm touches neither itself nor the other."""
        if self.is_clear(a, b):
            return ()
        start, end = _angles(a), _angles(b)
        vias = self._vias
        length = np.abs(vias - start).max(axis=1) + np.abs(vias - end).max(axis=1)
        for batch in np.array_split(np.argsort(length, kind="stable"), max(1, len(vias) // 64)):
            stops = vias[batch]
            clear = self._legs_clear(np.broadcast_to(start, stops.shape), stops)
            clear &= self._legs_clear(stops, np.broadcast_to(end, stops.shape))
            if clear.any():
                return (JointPose(*(float(v) for v in stops[int(clear.argmax())])),)
        raise ArmPathError("arm has no safe way between rest and the piece")

    def _via_poses(self) -> np.ndarray:
        cfg = self.config
        margin = cfg.joint_limit_margin_deg
        limits = (cfg.shoulder_limits_deg, cfg.elbow_limits_deg, cfg.wrist_limits_deg)
        axes = [np.arange(low + margin, high - margin + 1e-6, _VIA_STEP_DEG) for low, high in limits]
        poses = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 3)
        return poses[self.clearance.margin(poses) >= 0.0]

    def _legs_clear(self, starts: np.ndarray, ends: np.ndarray) -> np.ndarray:
        """Per row: does the straight joint move keep the safety margin all the way?"""
        largest = float(np.abs(ends - starts).max())
        count = max(1, math.ceil(largest / _CLEARANCE_STEP_DEG))
        fractions = np.linspace(0.0, 1.0, count + 1)[:, None, None]
        path = starts + (ends - starts) * fractions
        margins = self.clearance.margin(path.reshape(-1, 3)).reshape(count + 1, -1)
        return margins.min(axis=0) >= 0.0

    @staticmethod
    def _sample(points: list[Point]) -> list[Point]:
        if len(points) < 2:
            raise ArmPathError("route needs at least a source and a destination")
        samples = [points[0]]
        for a, b in zip(points, points[1:]):
            count = max(1, math.ceil(math.hypot(b.x_mm - a.x_mm, b.y_mm - a.y_mm) / SAMPLE_MM))
            for index in range(1, count + 1):
                t = index / count
                samples.append(
                    Point(a.x_mm + (b.x_mm - a.x_mm) * t, a.y_mm + (b.y_mm - a.y_mm) * t)
                )
        return samples

    def _postures(self, point: Point) -> tuple[np.ndarray, np.ndarray]:
        """Joint angles for every sampled distal-link heading, plus which are allowed."""
        cfg = self.config
        l1, l2, l3 = cfg.link_1_mm, cfg.link_2_mm, cfg.link_3_mm
        heading = math.radians(cfg.forward_angle_deg)
        dx, dy = point.x_mm - cfg.base_x_mm, point.y_mm - cfg.base_y_mm
        x = math.cos(heading) * dx + math.sin(heading) * dy
        y = -math.sin(heading) * dx + math.cos(heading) * dy
        wrist_x = x - l3 * np.cos(self._phi)
        wrist_y = y - l3 * np.sin(self._phi)
        cos_elbow = (wrist_x**2 + wrist_y**2 - l1 * l1 - l2 * l2) / (2.0 * l1 * l2)
        allowed = np.abs(cos_elbow) <= 1.0
        # The elbow window is 0..180 degrees, so there is one bend direction only.
        elbow = np.arccos(np.clip(cos_elbow, -1.0, 1.0))
        shoulder = np.arctan2(wrist_y, wrist_x) - np.arctan2(
            l2 * np.sin(elbow), l1 + l2 * np.cos(elbow)
        )
        wrist = self._phi - shoulder - elbow
        joints = np.degrees(np.stack([shoulder, elbow, wrist], axis=1))
        limits = (cfg.shoulder_limits_deg, cfg.elbow_limits_deg, cfg.wrist_limits_deg)
        for joint, (low, high) in enumerate(limits):
            # Shift by whole turns to the copy nearest the middle of the window.
            middle = (low + high) / 2.0
            joints[:, joint] = middle + (joints[:, joint] - middle + 180.0) % 360.0 - 180.0
            margin = cfg.joint_limit_margin_deg
            allowed &= (joints[:, joint] >= low + margin) & (joints[:, joint] <= high - margin)
        for joint in (1, 2):
            fold = np.abs((joints[:, joint] + 90.0) % 180.0 - 90.0)
            allowed &= fold >= cfg.singularity_margin_deg
        if allowed.any():
            allowed[allowed] = self.clearance.margin(joints[allowed]) >= 0.0
        return joints, allowed

    def _continuous_poses(self, samples: list[Point]) -> list[JointPose]:
        """Shortest smooth posture sequence (dynamic programme over the arm's free heading)."""
        shifts = range(-MAX_PHI_CHANGE_DEG, MAX_PHI_CHANGE_DEG + 1)
        joints, allowed = self._postures(samples[0])
        cost = np.where(allowed, 0.0, np.inf)
        layers = [joints]
        previous: list[np.ndarray] = []
        for point in samples[1:]:
            next_joints, next_allowed = self._postures(point)
            options = np.full((len(shifts), len(cost)), np.inf)
            for row, shift in enumerate(shifts):
                delta = np.abs(next_joints - np.roll(joints, shift, axis=0))
                step = np.where(
                    delta.max(axis=1) <= MAX_JOINT_CHANGE_DEG, (delta**2).sum(axis=1), np.inf
                )
                options[row] = np.roll(cost, shift) + step
            best = options.argmin(axis=0)
            cost = np.where(next_allowed, options.min(axis=0), np.inf)
            if not np.isfinite(cost).any():
                raise ArmPathError(
                    f"arm cannot follow the route smoothly near "
                    f"({point.x_mm:.0f}, {point.y_mm:.0f}) mm"
                )
            previous.append((np.arange(len(cost)) - (best - MAX_PHI_CHANGE_DEG)) % len(cost))
            joints = next_joints
            layers.append(joints)
        index = int(cost.argmin())
        chosen = [index]
        for step_back in reversed(previous):
            index = int(step_back[index])
            chosen.append(index)
        chosen.reverse()
        return [
            JointPose(*(float(value) for value in layer[i]))
            for layer, i in zip(layers, chosen, strict=True)
        ]

    def _thin(self, samples: list[Point], poses: list[JointPose]) -> list[JointPose]:
        """Drop waypoints wherever joint interpolation alone already holds the line."""
        kept = [poses[0]]
        start = 0
        while start < len(poses) - 1:
            end = start + 1
            while end + 1 < len(poses) and self._holds_line(samples, poses, start, end + 1):
                end += 1
            if end == start + 1 and not self._holds_line(samples, poses, start, end):
                raise ArmPathError("arm motion strays from the planned route")
            kept.append(poses[end])
            start = end
        return kept

    def _holds_line(
        self, samples: list[Point], poses: list[JointPose], start: int, end: int
    ) -> bool:
        a, b = poses[start], poses[end]
        if end > start + 1 and not self.is_clear(a, b):
            return False
        count = max(2, math.ceil(largest_joint_change(a, b) / _CHECK_STEP_DEG))
        progress = start
        for index in range(1, count):
            tool = self.kinematics.forward(interpolate_joints(a, b, index / count))[-1]
            # Only move forward along the route, so a shortcut across a detour is rejected.
            while (
                progress < end - 1
                and distance_to_segment(tool, samples[progress], samples[progress + 1])
                > distance_to_segment(tool, samples[progress + 1], samples[progress + 2])
            ):
                progress += 1
            if (
                distance_to_segment(tool, samples[progress], samples[progress + 1])
                > PATH_TOLERANCE_MM
            ):
                return False
        # Every skipped route sample must also be visited, not just cut past.
        return all(
            min(
                math.hypot(tool.x_mm - s.x_mm, tool.y_mm - s.y_mm)
                for tool in self._tools(a, b, count)
            )
            <= SAMPLE_MM
            for s in samples[start + 1 : end]
        )

    def _tools(self, a: JointPose, b: JointPose, count: int) -> list[Point]:
        return [
            self.kinematics.forward(interpolate_joints(a, b, index / count))[-1]
            for index in range(count + 1)
        ]
