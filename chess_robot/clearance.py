"""Keeps the physical arm bodies apart: link against link, and arm against parked arm.

The puck planner treats the arm as a point (the magnet). The real links have
width. Links 1 and 3 are at the same height above the table and link 2 is one
level below, next to the magnet, so only parts on the same level can touch.

The sizes here are also the outlines of the printed parts: ``cad/dimensions.py`` reads
them from this file, and ``tests/test_printed_parts.py`` measures the exported parts.
"""

from __future__ import annotations

import numpy as np

from .config import ArmConfig

SHOULDER_RADIUS_MM = 31.0  # bearing housing at the shoulder, around the larger bearings
JOINT_RADIUS_MM = 24.0  # bearing housing at the elbow and at the wrist
UPPER_ARM_HALF_WIDTH_MM = 19.0  # link 1 between the housings; room for its aluminium rods
LINK_HALF_WIDTH_MM = 14.0  # link 3 between the housings
TIP_RADIUS_MM = 12.0  # upper part of link 3 above the magnet
LOWER_LINK_HALF_WIDTH_MM = 16.0  # link 2, including the round ends
TOOL_RADIUS_MM = 18.0  # magnet and pickup sensor, below link 3
BASE_POST_RADIUS_MM = 20.0  # post under the shoulder, at the height of link 2
MARGIN_MM = 4.0  # servo error, play and cables

Array = np.ndarray


def _segment_distance(p1: Array, p2: Array, q1: Array, q2: Array) -> Array:
    """Shortest distance between segments p1-p2 and q1-q2 (arrays of xy rows)."""

    def to_segment(p: Array, a: Array, b: Array) -> Array:
        d = b - a
        dx, dy = d[..., 0], d[..., 1]
        px, py = p[..., 0] - a[..., 0], p[..., 1] - a[..., 1]
        t = np.clip((px * dx + py * dy) / np.maximum(dx * dx + dy * dy, 1e-9), 0.0, 1.0)
        return np.hypot(px - t * dx, py - t * dy)

    def side(a: Array, b: Array, c: Array) -> Array:
        u, v = b - a, c - a
        return u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]

    distance = np.minimum(
        np.minimum(to_segment(p1, q1, q2), to_segment(p2, q1, q2)),
        np.minimum(to_segment(q1, p1, p2), to_segment(q2, p1, p2)),
    )
    crossing = (side(p1, p2, q1) * side(p1, p2, q2) < 0) & (
        side(q1, q2, p1) * side(q1, q2, p2) < 0
    )
    return np.where(crossing, 0.0, distance)


class ArmClearance:
    """Free space around one arm's links, in the arm's own frame.

    The other arm is assumed to be parked, mirrored through the table centre.
    """

    def __init__(self, config: ArmConfig) -> None:
        self.config = config
        heading = np.radians(config.forward_angle_deg)
        # Table centre in the arm frame. The other arm is this one turned half a
        # turn around that point.
        cos, sin = np.cos(heading), np.sin(heading)
        centre = np.array(
            [
                -cos * config.base_x_mm - sin * config.base_y_mm,
                sin * config.base_x_mm - cos * config.base_y_mm,
            ]
        )
        home = np.array(
            [[config.home_shoulder_deg, config.home_elbow_deg, config.home_wrist_deg]]
        )
        self._parked = [2.0 * centre - joint for joint in self._joints(home)]

    def _joints(self, angles_deg: Array) -> list[Array]:
        cfg = self.config
        heading = np.zeros(len(angles_deg))
        points = [np.zeros((len(angles_deg), 2))]
        for joint, length in enumerate((cfg.link_1_mm, cfg.link_2_mm, cfg.link_3_mm)):
            heading = heading + np.radians(angles_deg[:, joint])
            points.append(
                points[-1] + length * np.stack([np.cos(heading), np.sin(heading)], axis=-1)
            )
        return points

    def margin(self, angles_deg: Array) -> Array:
        """Free millimetres beyond the safety margin per pose. Negative is too close."""
        base, elbow, wrist, tool = self._joints(np.atleast_2d(np.asarray(angles_deg, float)))
        p_base, p_elbow, p_wrist, p_tool = (
            np.broadcast_to(point, base.shape) for point in self._parked
        )
        shoulder, joint = SHOULDER_RADIUS_MM, JOINT_RADIUS_MM
        upper, link, tip = UPPER_ARM_HALF_WIDTH_MM, LINK_HALF_WIDTH_MM, TIP_RADIUS_MM
        lower, head = LOWER_LINK_HALF_WIDTH_MM, TOOL_RADIUS_MM
        post = BASE_POST_RADIUS_MM

        # Outlines as rounded bars: two end points and a radius.
        link_1 = [(base, elbow, upper), (base, base, shoulder), (elbow, elbow, joint)]
        link_3 = [(wrist, tool, link), (wrist, wrist, joint), (tool, tool, tip)]
        parked = [
            (p_base, p_elbow, upper),
            (p_base, p_base, shoulder),
            (p_elbow, p_elbow, joint),
            (p_wrist, p_tool, link),
            (p_wrist, p_wrist, joint),
            (p_tool, p_tool, tip),
        ]
        # Lower level: link 2, the magnet head, and the round base posts.
        link_2, magnet = (elbow, wrist, lower), (tool, tool, head)
        parked_low = [
            (p_elbow, p_wrist, lower),
            (p_tool, p_tool, head),
            (p_base, p_base, post),
        ]
        pairs = [(a, b) for a in link_1 for b in link_3]
        # Link 1 is too short to reach the parked arm, so it needs no check against it.
        pairs += [(a, b) for a in link_3 for b in parked]
        pairs += [(a, b) for a in (link_2, magnet) for b in parked_low]
        pairs += [(a, (base, base, post)) for a in (link_2, magnet)]
        pairs.append((link_2, magnet))
        a1, a2, b1, b2 = (
            np.stack([pair[side][end] for pair in pairs]) for side in (0, 1) for end in (0, 1)
        )
        radii = np.array([a[2] + b[2] for a, b in pairs])
        gaps = _segment_distance(a1, a2, b1, b2) - radii[:, None]
        return gaps.min(axis=0) - MARGIN_MM
