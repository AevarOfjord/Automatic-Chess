"""Check that no two parts of an arm occupy the same space, at rest and while turning.

    python cad/check_fit.py

Every joint is turned through the angles the software uses, and the real solids are
intersected. Shared volume above a rounding limit is a collision.
"""

from __future__ import annotations

import itertools
import sys

import build_parts as parts
import dimensions as d
from chess_robot.arm_path import ArmPathPlanner

LIMIT_MM3 = 0.5


def overlap(a, b) -> float:
    one, two = a.val().BoundingBox(), b.val().BoundingBox()
    apart = any(
        getattr(one, f"{axis}max") <= getattr(two, f"{axis}min")
        or getattr(two, f"{axis}max") <= getattr(one, f"{axis}min")
        for axis in "xyz"
    )
    return 0.0 if apart else a.intersect(b).val().Volume()


def check(pose: tuple[float, float, float]) -> list[str]:
    solids = parts.arm_solids(*pose)
    solids["base"] = parts.base().rotate((0, 0, 0), (0, 0, 1), -d.ARM.forward_angle_deg)
    solids["surface"] = (
        parts.cq.Workplane("XY", origin=(0, d.BASE_TO_SURFACE + d.SURFACE_H / 2, -d.SURFACE_T))
        .rect(d.SURFACE_W, d.SURFACE_H)
        .extrude(d.SURFACE_T)
        .rotate((0, 0, 0), (0, 0, 1), -d.ARM.forward_angle_deg)
    )
    found = []
    for (name_a, a), (name_b, b) in itertools.combinations(solids.items(), 2):
        volume = overlap(a, b)
        if volume > LIMIT_MM3:
            found.append(f"{pose}: {name_a} and {name_b} share {volume:.1f} mm3")
    lowest = min(s.val().BoundingBox().zmin for n, s in solids.items() if n not in ("base", "surface"))
    if lowest < d.PUCK_H + 0.5:
        found.append(f"{pose}: lowest moving part is {lowest:.1f} mm up, pucks are {d.PUCK_H} mm")
    return found


def poses() -> list[tuple[float, float, float]]:
    """Rest, and a spread of the tightest poses the planner still accepts."""
    planner = ArmPathPlanner(d.ARM)
    vias = planner._vias
    margins = planner.clearance.margin(vias)
    tightest = vias[margins.argsort()][:120:12]
    extremes = [vias[vias[:, joint].argmin()] for joint in range(3)]
    extremes += [vias[vias[:, joint].argmax()] for joint in range(3)]
    home = (d.ARM.home_shoulder_deg, d.ARM.home_elbow_deg, d.ARM.home_wrist_deg)
    return [home, *(tuple(float(v) for v in pose) for pose in (*tightest, *extremes))]


def main() -> int:
    problems = []
    todo = poses()
    for pose in todo:
        problems += check(pose)
    print("\n".join(problems) or f"No part touches another in {len(todo)} poses.")
    if d.SPLINE_GRIP < 2.5:
        problems.append("horn")
        print(f"The horn grips only {d.SPLINE_GRIP:.1f} mm of the servo spline")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
