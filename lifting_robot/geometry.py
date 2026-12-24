"""Where everything stands, in millimetres. The numbers come from source/gen.py.

The world's origin is the middle of the board, x runs from file a to file h and y from
rank 1 to rank 8. Both arms are the same part, turned half a turn, so each arm has its
own frame with its shoulder at the origin and the board in front of it (+y).
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from enum import Enum

LINK = 195.0
SHOULDER_Y = 225.0
SQUARE = 35.0
SLOTS = 16

# Travel the parts allow. Past it an arm meets its own cable or gear cover.
LIMITS = {"shoulder": (-52.0, 115.0), "elbow": (0.0, 150.0), "lift": (0.0, 55.0), "grip": (0.0, 24.0)}
JOINTS = tuple(LIMITS)
# Outside the board, clear of everything the other arm does
REST = (-50.0, 100.0)
LIFT_UP = 55.0
GRIP_OPEN = 24.0
# Outline of an arm seen from above, a little larger than the parts
UPPER_RADIUS = 34.0
FOREARM_RADIUS = 29.0

Point = tuple[float, float]
Pose = tuple[float, float]  # shoulder and elbow, in degrees


class Side(str, Enum):
    IVORY = "ivory"
    RED = "red"

    @property
    def other(self) -> "Side":
        return Side.RED if self is Side.IVORY else Side.IVORY


def _slot(index: int) -> Point:
    """A tray place in the frame of the arm that owns it. Place 0 is the spare queen's."""
    column, row = index // 4, index % 4
    return (-206.5, -171.5, 171.5, 206.5)[column], SHOULDER_Y - 3.5 * SQUARE + row * SQUARE


def to_arm(side: Side, point: Point) -> Point:
    x, y = point
    return (x, y + SHOULDER_Y) if side is Side.IVORY else (-x, SHOULDER_Y - y)


def to_world(side: Side, point: Point) -> Point:
    x, y = point
    return (x, y - SHOULDER_Y) if side is Side.IVORY else (-x, SHOULDER_Y - y)


def slot_name(side: Side, index: int) -> str:
    return f"{side.value}:{index}"


def place_point(place: str) -> Point:
    """World position of a square such as ``e4`` or a tray place such as ``ivory:3``."""
    if ":" in place:
        side, index = place.split(":")
        if not 0 <= int(index) < SLOTS:
            raise ValueError(f"no such place: {place}")
        return to_world(Side(side), _slot(int(index)))
    if len(place) != 2 or place[0] not in "abcdefgh" or place[1] not in "12345678":
        raise ValueError(f"no such place: {place}")
    return ("abcdefgh".index(place[0]) - 3.5) * SQUARE, (int(place[1]) - 4.5) * SQUARE


def reaches(side: Side, place: str) -> bool:
    """Every arm reaches the whole board, and only the trays on its own half."""
    return ":" not in place or place.startswith(side.value)


def inverse(point: Point) -> Pose:
    """Joint angles that put the fingers over a point in the arm's own frame."""
    x, y = point
    reach = math.hypot(x, y)
    if reach >= 2 * LINK:
        raise ValueError(f"({x:.0f}, {y:.0f}) is out of reach")
    half = math.degrees(math.acos(reach / (2 * LINK)))
    pose = math.degrees(math.atan2(y, x)) - half, 2 * half
    for name, value in zip(("shoulder", "elbow"), pose):
        low, high = LIMITS[name]
        if not low <= value <= high:
            raise ValueError(f"({x:.0f}, {y:.0f}) needs the {name} at {value:.0f} degrees")
    return pose


def forward(pose: Pose) -> Point:
    shoulder, both = math.radians(pose[0]), math.radians(pose[0] + pose[1])
    return LINK * (math.cos(shoulder) + math.cos(both)), LINK * (math.sin(shoulder) + math.sin(both))


def pose_for(side: Side, place: str) -> Pose:
    if not reaches(side, place):
        raise ValueError(f"the {side.value} arm cannot reach {place}")
    return inverse(to_arm(side, place_point(place)))


def outline(side: Side, pose: Pose) -> list[tuple[Point, Point, float]]:
    """The two links seen from above: from, to and half width, in world coordinates."""
    angle = math.radians(pose[0])
    shoulder = to_world(side, (0.0, 0.0))
    elbow = to_world(side, (LINK * math.cos(angle), LINK * math.sin(angle)))
    return [(shoulder, elbow, UPPER_RADIUS), (elbow, to_world(side, forward(pose)), FOREARM_RADIUS)]


def _point_to_line(p: Point, a: Point, b: Point) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _cross(a: Point, b: Point, c: Point) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def clearance(first: Pose, second: Pose, side: Side = Side.IVORY) -> float:
    """Gap between ``side``'s arm and the other one, seen from above. Negative if they overlap."""
    best = math.inf
    for a, b, wide in outline(side, first):
        for c, d, other_wide in outline(side.other, second):
            if _cross(a, b, c) * _cross(a, b, d) < 0 and _cross(c, d, a) * _cross(c, d, b) < 0:
                gap = 0.0
            else:
                gap = min(
                    _point_to_line(a, c, d), _point_to_line(b, c, d),
                    _point_to_line(c, a, b), _point_to_line(d, a, b),
                )
            best = min(best, gap - wide - other_wide)
    return best


def swing(start: Pose, end: Pose, step_deg: float = 2.0) -> Iterator[Pose]:
    """The poses an arm passes when both joints start and stop together."""
    count = max(1, math.ceil(max(abs(end[0] - start[0]), abs(end[1] - start[1])) / step_deg))
    for i in range(count + 1):
        f = i / count
        yield start[0] + (end[0] - start[0]) * f, start[1] + (end[1] - start[1]) * f


def all_places(side: Side) -> list[str]:
    squares = [f + r for f in "abcdefgh" for r in "12345678"]
    return squares + [slot_name(side, i) for i in range(SLOTS)]
