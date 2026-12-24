"""Turns servo counts into joint angles, using what a person showed the robot by hand.

A horn can be screwed on at any angle and a servo may count either way, so nothing is
assumed: the person holds the fingers over known squares and the zero and the direction
of each joint follow from that.
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from .bus import BIG, SMALL, Family
from .geometry import LIMITS, Pose, Side, forward, pose_for

# The lift gear has 24 teeth of module 1
LIFT_MM_PER_TURN = 24 * math.pi
FAMILY: dict[str, Family] = {"shoulder": BIG, "elbow": BIG, "lift": SMALL, "grip": SMALL}
SERVO_IDS = {
    Side.IVORY: {"shoulder": 1, "elbow": 2, "lift": 1, "grip": 2},
    Side.RED: {"shoulder": 3, "elbow": 4, "lift": 3, "grip": 4},
}
# In the arm's own view: far apart, so a wrong direction cannot look right.
SQUARES = {Side.IVORY: ("a1", "h1", "d4", "a8", "h8"), Side.RED: ("h8", "a8", "e5", "h1", "a1")}
MAX_MISS_MM = 4.0  # how far off the fingers still catch a knob
# Room past each limit inside the count, for small corrections
MARGIN_COUNTS = {BIG: 40, SMALL: 4}
# The SC09 leaves the factory with travel from 20 to 1003
COUNT_RANGE = {BIG: (0, 4095), SMALL: (20, 1003)}


class CalibrationError(ValueError):
    pass


@dataclass(frozen=True)
class JointMap:
    """count = zero + per_unit * value, where value is in degrees, or mm for the lift."""

    zero: float
    per_unit: float

    def count(self, value: float) -> int:
        return round(self.zero + self.per_unit * value)

    def value(self, count: float) -> float:
        return (count - self.zero) / self.per_unit


@dataclass(frozen=True)
class ArmCalibration:
    joints: dict[str, JointMap]
    # Grip angle where the fingers stop on a knob and on nothing. None: not measured.
    grip_on_knob: float | None = None
    grip_on_nothing: float | None = None

    @property
    def feels_pieces(self) -> bool:
        """Whether the two differ enough to tell a held piece from an empty grip."""
        if self.grip_on_knob is None or self.grip_on_nothing is None:
            return False
        return self.grip_on_knob - self.grip_on_nothing >= 4 * SMALL.deg_per_count

    @property
    def empty_below(self) -> float:
        assert self.grip_on_knob is not None and self.grip_on_nothing is not None
        return (self.grip_on_knob + self.grip_on_nothing) / 2

    def count_limits(self, joint: str) -> tuple[int, int]:
        """The travel that is stored inside the servo itself."""
        family, mapping = FAMILY[joint], self.joints[joint]
        low, high = LIMITS[joint]
        if joint == "grip":
            low -= 15  # it has to press past the point of contact
        ends = sorted((mapping.count(low), mapping.count(high)))
        margin, (first, last) = MARGIN_COUNTS[family], COUNT_RANGE[family]
        if ends[0] - margin < first or ends[1] + margin > last:
            fix = (
                "Take the lift gear off, run `servo center` on that servo, set the head halfway up "
                "and put the gear back on."
                if joint == "lift"
                else "Take the driven finger off, run `servo center` on that servo, and put it back on half open."
                if joint == "grip"
                else "Calibrate again, starting with the arm in its middle position."
            )
            raise CalibrationError(f"the {joint} servo runs out of travel ({ends[0]} to {ends[1]}). {fix}")
        return ends[0] - margin, ends[1] + margin


def fit_joints(side: Side, samples: dict[str, tuple[int, int]]) -> tuple[dict[str, JointMap], dict[str, float]]:
    """Shoulder and elbow maps from the counts read over known squares, and each square's miss in mm."""
    if len(samples) < 3:
        raise CalibrationError("at least three squares are needed")
    maps: dict[str, JointMap] = {}
    poses = {square: pose_for(side, square) for square in samples}
    for index, joint in enumerate(("shoulder", "elbow")):
        fits = []
        for sign in (1, -1):
            per_deg = sign / BIG.deg_per_count
            zeros = [counts[index] - per_deg * poses[sq][index] for sq, counts in samples.items()]
            zero = sum(zeros) / len(zeros)
            error = max(abs(z - zero) for z in zeros) * BIG.deg_per_count
            fits.append((error, JointMap(zero, per_deg)))
        fits.sort(key=lambda fit: fit[0])
        if fits[1][0] < 5 * max(fits[0][0], 1.0):
            raise CalibrationError(
                f"the {joint} readings do not agree with the board. Was the arm held over the right squares, "
                "with its elbow on its right-hand side?"
            )
        maps[joint] = fits[0][1]
    misses = {}
    for square, counts in samples.items():
        seen: Pose = maps["shoulder"].value(counts[0]), maps["elbow"].value(counts[1])
        misses[square] = math.dist(forward(seen), forward(poses[square]))
    return maps, misses


def lift_map(down: int, raised: int) -> JointMap:
    """From the count with the fingers under a knob, and one with the head raised a good way."""
    if abs(raised - down) < 200:
        raise CalibrationError("the head has to be raised at least 15 mm between the two readings")
    counts_per_mm = 360 / LIFT_MM_PER_TURN / SMALL.deg_per_count
    return JointMap(float(down), math.copysign(counts_per_mm, raised - down))


def grip_map(closed: int, opened: int) -> JointMap:
    if abs(opened - closed) < 25:
        raise CalibrationError("the fingers have to be opened further between the two readings")
    return JointMap(float(closed), math.copysign(1 / SMALL.deg_per_count, opened - closed))


def load(path: Path) -> dict[Side, ArmCalibration]:
    if not path.exists():
        return {}
    arms = {}
    for name, arm in json.loads(path.read_text(encoding="utf-8")).items():
        joints = {joint: JointMap(**values) for joint, values in arm.pop("joints").items()}
        arms[Side(name)] = ArmCalibration(joints, **arm)
    return arms


def save(path: Path, arms: dict[Side, ArmCalibration]) -> None:
    write_json(path, {side.value: asdict(arm) for side, arm in arms.items()})


def write_json(path: Path, data: object) -> None:
    """Replaces the file in one step: a crash while writing must not destroy the old one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(temporary, path)
