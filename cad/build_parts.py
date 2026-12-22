"""Build the printed parts and a posed assembly with CadQuery.

    pip install -r cad/requirements.txt
    python cad/build_parts.py            # writes cad/stl/*.stl and cad/step/*.step

Part frames: link parts have their first joint axis at x = y = 0 and point along +x,
with z = 0 at the play surface. STL files are turned and dropped onto the print bed.
"""

from __future__ import annotations

import math
from pathlib import Path

import cadquery as cq
import dimensions as d

OUT = Path(__file__).resolve().parent


def cylinder(diameter: float, z0: float, z1: float, x: float = 0, y: float = 0) -> cq.Workplane:
    return cq.Workplane("XY", origin=(x, y, z0)).circle(diameter / 2).extrude(z1 - z0)


def box(x0: float, x1: float, half: float, z0: float, z1: float) -> cq.Workplane:
    return (
        cq.Workplane("XY", origin=((x0 + x1) / 2, 0, z0))
        .rect(x1 - x0, 2 * half)
        .extrude(z1 - z0)
    )


def holes(points, diameter: float, z0: float, z1: float) -> cq.Workplane:
    return cq.Workplane("XY", origin=(0, 0, z0)).pushPoints(points).circle(diameter / 2).extrude(z1 - z0)


def circle_points(count: int, diameter: float, x: float = 0, start_deg: float = 45.0):
    return [
        (
            x + diameter / 2 * math.cos(math.radians(start_deg + 360 * i / count)),
            diameter / 2 * math.sin(math.radians(start_deg + 360 * i / count)),
        )
        for i in range(count)
    ]


RING_SCREWS = {"count": 4, "diameter": 42.6}


def joint_cut(x: float, along: int) -> cq.Workplane:
    """Everything removed for one bearing and servo. ``along`` is where the servo points."""
    cut = cylinder(d.BEARING_BORE, d.Z_UPPER - 1, d.Z_BEARING_TOP, x)
    pocket_floor = d.Z_SERVO - d.SERVO_FLANGE_TO_BOSS - 1.5
    chamber_top = d.Z_HORN_BOTTOM + 2.0
    cut = cut.union(cylinder(d.LIP_BORE, d.Z_BEARING_TOP - 1, chamber_top, x))
    # Close the round chamber at 45 degrees, so it prints without support inside.
    slope = d.LIP_BORE / 2 - d.SERVO_W / 2
    cone = (
        cq.Workplane("XY", origin=(x, 0, chamber_top))
        .circle(d.LIP_BORE / 2)
        .workplane(offset=slope)
        .circle(d.SERVO_W / 2)
        .loft()
    )
    cut = cut.union(cone)
    near = -(d.SERVO_SHAFT_TO_END + d.SERVO_GAP)
    far = d.SERVO_L - d.SERVO_SHAFT_TO_END + d.SERVO_GAP
    pocket = box(near, far, d.SERVO_W / 2 + d.SERVO_GAP, pocket_floor, d.Z_SERVO + 1)
    middle = d.SERVO_L / 2 - d.SERVO_SHAFT_TO_END
    screws = [
        (middle + sx * d.SERVO_HOLES_L / 2, sy * d.SERVO_HOLES_W / 2)
        for sx in (-1, 1)
        for sy in (-1, 1)
    ]
    pocket = pocket.union(holes(screws, d.INSERT_D, d.Z_SERVO - d.INSERT_L - 1, d.Z_SERVO + 1))
    if along < 0:
        pocket = pocket.rotate((0, 0, 0), (0, 0, 1), 180)
    cut = cut.union(pocket.translate((x, 0, 0)))
    pilot = circle_points(**RING_SCREWS, x=x)
    return cut.union(holes(pilot, 2.1, d.Z_UPPER - 1, d.Z_UPPER + 10))


def cable_slots(xs, z_top: float) -> cq.Workplane:
    """Pairs of slots through the top edges for cable ties."""
    cut = None
    for x in xs:
        tunnel = (
            cq.Workplane("XZ", origin=(x, d.LINK_HALF + 1, z_top - 5))
            .rect(4.5, 2.2)
            .extrude(2 * d.LINK_HALF + 2)
        )
        cut = tunnel if cut is None else cut.union(tunnel)
    return cut


def link_1() -> cq.Workplane:
    body = box(0, d.L1, d.LINK_HALF, d.Z_UPPER, d.Z_SERVO)
    for x in (0.0, d.L1):
        body = body.union(cylinder(2 * d.JOINT_R, d.Z_UPPER, d.Z_SERVO, x))
    body = body.cut(joint_cut(0, 1)).cut(joint_cut(d.L1, -1))
    return body.cut(cable_slots((60, 100, 140), d.Z_SERVO))


def link_2() -> cq.Workplane:
    body = box(0, d.L2, d.LOWER_HALF, d.Z_LOWER_BOTTOM, d.Z_LOWER_TOP)
    for x in (0.0, d.L2):
        body = body.union(cylinder(2 * d.LOWER_HALF, d.Z_LOWER_BOTTOM, d.Z_LOWER_TOP, x))
    for x in (0.0, d.L2):
        body = body.union(hub(x)).cut(hub_cut(x))
    return body


def hub(x: float) -> cq.Workplane:
    """Shoulder and boss that carry the two bearings' inner rings."""
    boss_top = d.Z_BEARING_TOP - 0.3  # the cap must press on the ring, not on the boss
    return cylinder(d.CAP_D, d.Z_LOWER_TOP, d.Z_BEARING_1, x).union(
        cylinder(d.BEARING_BOSS, d.Z_BEARING_1 - 0.01, boss_top, x)
    )


def hub_cut(x: float) -> cq.Workplane:
    top = d.Z_BEARING_TOP
    return holes(circle_points(4, d.HORN_CIRCLE, x), d.INSERT_D, top - 9, top + 1)


def link_3() -> cq.Workplane:
    slope_start = 90.0
    side = (
        cq.Workplane("XZ", origin=(0, d.LINK_HALF, 0))
        .polyline(
            [
                (0, d.Z_UPPER),
                (d.L3, d.Z_UPPER),
                (d.L3, d.Z_TIP_TOP),
                (slope_start, d.Z_SERVO),
                (0, d.Z_SERVO),
            ]
        )
        .close()
        .extrude(2 * d.LINK_HALF)
    )
    outline = (
        cq.Workplane("XY", origin=(0, 0, d.Z_UPPER))
        .polyline(
            [
                (0, -d.LINK_HALF),
                (slope_start, -d.LINK_HALF),
                (d.L3, -d.TIP_R),
                (d.L3, d.TIP_R),
                (slope_start, d.LINK_HALF),
                (0, d.LINK_HALF),
            ]
        )
        .close()
        .extrude(d.Z_SERVO - d.Z_UPPER)
    )
    body = side.intersect(outline)
    body = body.union(cylinder(2 * d.TIP_R, d.Z_UPPER, d.Z_TIP_TOP, d.L3))
    body = body.union(cylinder(2 * d.JOINT_R, d.Z_UPPER, d.Z_SERVO))
    body = body.cut(joint_cut(0, 1))
    body = body.cut(cylinder(d.M3, d.Z_UPPER - 1, d.Z_TIP_TOP + 1, d.L3))
    body = body.cut(holes(tool_screws(d.L3), d.INSERT_D, d.Z_UPPER - 1, d.Z_UPPER + d.INSERT_L + 1))
    # Channel for the magnet and sensor wires: down through the tip, behind the magnet.
    body = body.cut(cylinder(5.0, d.Z_UPPER - 1, d.Z_SERVO, d.L3 - 24))
    return body.cut(cable_slots((60, 85), d.Z_SERVO))


def tool_screws(x: float = 0.0):
    return [(x, -7.5), (x, 7.5)]


def tool_head() -> cq.Workplane:
    """Holds the magnet and the infrared sensor. Origin on the magnet axis."""
    plate = cylinder(2 * d.TIP_R, d.Z_TOOL_PLATE, d.Z_UPPER)
    sensor_x = -d.SENSOR_OFFSET
    half = d.SENSOR_L / 2 + 1.6
    z_face = d.Z_MAGNET_FACE + d.SENSOR_RECESS
    outer = -math.sqrt(d.TOOL_R**2 - half**2) + 0.05
    plate = plate.union(box(outer, 0, half, d.Z_TOOL_PLATE, d.Z_UPPER))
    leg = box(outer, -(d.MAGNET_D / 2 + 0.3), half, z_face, d.Z_UPPER)
    body = plate.union(leg)
    pocket = box(
        sensor_x - d.SENSOR_W / 2 - 0.15,
        sensor_x + d.SENSOR_W / 2 + 0.15,
        d.SENSOR_L / 2 + 0.15,
        z_face - 1,
        z_face + d.SENSOR_H,
    )
    body = body.cut(pocket)
    body = body.cut(box(sensor_x - 2, sensor_x + 2, 3.5, z_face, d.Z_UPPER + 1))
    body = body.cut(cylinder(d.M3, d.Z_TOOL_PLATE - 1, d.Z_UPPER + 1))
    body = body.cut(holes(tool_screws(), d.M3, d.Z_TOOL_PLATE - 1, d.Z_UPPER + 1))
    # Heads sit flush, behind the magnet.
    return body.cut(holes(tool_screws(), 6.4, d.Z_TOOL_PLATE - 1, d.Z_TOOL_PLATE + 1.9))


def base() -> cq.Workplane:
    z0 = -d.SURFACE_T
    y_mid = (d.BASE_TO_SURFACE - d.BASE_PLATE_OUT) / 2
    plate = (
        cq.Workplane("XY", origin=(0, y_mid, z0))
        .rect(d.BASE_PLATE_W, d.BASE_TO_SURFACE + d.BASE_PLATE_OUT)
        .extrude(d.BASE_PLATE_T)
        .edges("|Z")
        .fillet(6)
    )
    post = cylinder(2 * d.POST_R, z0, d.Z_LOWER_TOP)
    foot = (
        cq.Workplane("XY", origin=(0, 0, z0 + d.BASE_PLATE_T))
        .circle(d.POST_R + 6)
        .workplane(offset=6)
        .circle(d.POST_R)
        .loft()
    )
    body = plate.union(post).union(foot).union(hub(0)).cut(hub_cut(0))
    bolts = [(sx * 43, y_mid + sy * 18) for sx in (-1, 1) for sy in (-1, 1)]
    body = body.cut(holes(bolts, 5.5, z0 - 1, z0 + d.BASE_PLATE_T + 1))
    # Notch on the edge that touches the play surface: line it up with x = 0.
    notch = cq.Workplane("XY", origin=(0, d.BASE_TO_SURFACE, z0 - 1)).polygon(4, 5).extrude(20)
    return body.cut(notch.intersect(box(-10, 10, 60, z0 - 1, z0 + d.BASE_PLATE_T + 1)))


def bearing_ring() -> cq.Workplane:
    ring = cylinder(2 * d.JOINT_R - 0.5, 0, d.RING_T).cut(cylinder(d.CAP_D + 2.4, -1, 9))
    for x, y in circle_points(**RING_SCREWS):
        ring = ring.cut(cylinder(2.8, -1, 9, x, y))
    return ring


def outer_spacer() -> cq.Workplane:
    return cylinder(d.BEARING_OD - 0.4, 0, d.BEARING_SPREAD).cut(
        cylinder(d.BEARING_OD - 4.4, -1, 20)
    )


def inner_spacer() -> cq.Workplane:
    # 0.1 mm shorter than the outer one: tightening the cap takes the play out.
    return cylinder(d.BEARING_ID + 4.0, 0, d.BEARING_SPREAD - 0.1).cut(
        cylinder(d.BEARING_ID + 0.3, -1, 20)
    )


def hub_cap() -> cq.Workplane:
    cap = cylinder(d.CAP_D - 1.0, 0, d.CAP_T)
    return cap.cut(holes(circle_points(4, d.HORN_CIRCLE), d.M3, -1, 9))


def magnet_shim() -> cq.Workplane:
    return cylinder(d.MAGNET_D, 0, d.SHIM_T).cut(cylinder(4, -1, 9))


def puck() -> cq.Workplane:
    body = cylinder(d.PUCK_D, 0, d.PUCK_H).edges().chamfer(0.4)
    return body.cut(cylinder(d.STEEL_D + 0.3, d.PUCK_H - d.STEEL_T - 0.1, 9))


def fit_gauge() -> cq.Workplane:
    """Print first: checks the servo pocket, its screw holes, a bearing hole and a boss."""
    z0 = d.Z_BEARING_2
    body = box(-24, 42, d.LINK_HALF, z0, d.Z_SERVO).union(cylinder(2 * d.JOINT_R, z0, d.Z_SERVO))
    body = body.cut(joint_cut(0, 1)).translate((0, 0, -z0))
    boss = cylinder(d.CAP_D, 0, 3, 0, 48).union(cylinder(d.BEARING_BOSS, 0, 12, 0, 48))
    boss = boss.cut(holes([(x, y + 48) for x, y in circle_points(4, d.HORN_CIRCLE)], d.INSERT_D, 3, 13))
    return body.union(boss).union(box(-5, 5, 60, 0, 3).intersect(
        cq.Workplane("XY", origin=(0, 30, -1)).rect(10, 20).extrude(9)))


def camera_mount() -> cq.Workplane:
    """Plate for a webcam with a 1/4 inch tripod thread, on 20 x 20 mm extrusion."""
    plate = cq.Workplane("XY").rect(60, 40).extrude(5).edges("|Z").fillet(4)
    plate = plate.cut(holes([(-22, 0), (22, 0)], 5.5, -1, 9))
    slot = cq.Workplane("XY", origin=(0, 0, -1)).slot2D(24, 6.6, 90).extrude(9)
    return plate.cut(slot)


# name -> (builder, how many for the whole robot, turned upside down for printing)
PARTS = {
    "fit_gauge": (fit_gauge, 1, False),
    "base": (base, 2, False),
    "link_1": (link_1, 2, False),
    "link_2": (link_2, 2, False),
    "link_3": (link_3, 2, False),
    "tool_head": (tool_head, 2, True),
    "bearing_ring": (bearing_ring, 6, False),
    "outer_spacer": (outer_spacer, 6, False),
    "inner_spacer": (inner_spacer, 6, False),
    "hub_cap": (hub_cap, 6, False),
    "magnet_shim": (magnet_shim, 8, False),
    "puck": (puck, 32, False),
    "camera_mount": (camera_mount, 1, False),
}


def servo() -> cq.Workplane:
    """Stand-in for the bought servo, shaft down, for the assembly and the fit check."""
    near = -d.SERVO_SHAFT_TO_END
    case = box(near, near + d.SERVO_L, d.SERVO_W / 2, d.Z_SERVO - d.SERVO_FLANGE_TO_BOSS,
               d.Z_SERVO + d.SERVO_REAR)
    middle = near + d.SERVO_L / 2
    ears = box(middle - d.SERVO_FLANGE_L / 2, middle + d.SERVO_FLANGE_L / 2, d.SERVO_W / 2,
               d.Z_SERVO, d.Z_SERVO + 2.5)
    shaft = cylinder(5.9, d.Z_SERVO - d.SERVO_FLANGE_TO_TIP, d.Z_SERVO)
    return case.union(ears).union(shaft)


def horn() -> cq.Workplane:
    z = d.Z_HORN_BOTTOM
    disc = cylinder(d.HORN_D, z, z + 2.5).union(cylinder(9, z, z + d.HORN_H))
    heads = holes(circle_points(4, d.HORN_CIRCLE), 5.7, z + 2.5, z + 2.5 + d.HORN_SCREW_HEAD)
    return disc.union(heads).cut(cylinder(5.9, z - 1, z + 9))


def bearings() -> cq.Workplane:
    out = None
    for z in (d.Z_BEARING_1, d.Z_BEARING_2):
        one = cylinder(d.BEARING_OD, z, z + d.BEARING_W).cut(cylinder(d.BEARING_ID, z - 1, z + 20))
        out = one if out is None else out.union(one)
    return out


def magnet() -> cq.Workplane:
    return cylinder(d.MAGNET_D, d.Z_MAGNET_FACE, d.Z_MAGNET_FACE + d.MAGNET_H)


def arm_solids(shoulder: float, elbow: float, wrist: float) -> dict[str, cq.Workplane]:
    """All parts of one arm, posed, with the shoulder axis at the origin."""

    def place(part, angle, x=0.0, y=0.0, z=0.0):
        return part.rotate((0, 0, 0), (0, 0, 1), angle).translate((x, y, z))

    a1, a2, a3 = shoulder, shoulder + elbow, shoulder + elbow + wrist
    ex, ey = d.L1 * math.cos(math.radians(a1)), d.L1 * math.sin(math.radians(a1))
    wx = ex + d.L2 * math.cos(math.radians(a2))
    wy = ey + d.L2 * math.sin(math.radians(a2))
    tx = wx + d.L3 * math.cos(math.radians(a3))
    ty = wy + d.L3 * math.sin(math.radians(a3))
    solids = {
        "link_1": place(link_1(), a1),
        "link_2": place(link_2(), a2, ex, ey),
        "link_3": place(link_3(), a3, wx, wy),
        "tool_head": place(tool_head(), a3, tx, ty),
        "magnet": place(magnet(), 0, tx, ty),
    }
    # name, x, y, angle of the servo body, angle of the hub below it
    joints = (("shoulder", 0, 0, a1, 0), ("elbow", ex, ey, a1 + 180, a2), ("wrist", wx, wy, a3, a2))
    for name, x, y, turned, lower in joints:
        solids[f"{name}_servo"] = place(servo(), turned, x, y)
        solids[f"{name}_horn"] = place(horn(), lower, x, y)
        solids[f"{name}_bearings"] = place(bearings(), 0, x, y)
        solids[f"{name}_ring"] = place(bearing_ring(), turned, x, y, d.Z_RING)
        solids[f"{name}_outer_spacer"] = place(outer_spacer(), 0, x, y, d.Z_BEARING_1 + d.BEARING_W)
        solids[f"{name}_inner_spacer"] = place(inner_spacer(), 0, x, y, d.Z_BEARING_1 + d.BEARING_W)
        solids[f"{name}_cap"] = place(hub_cap(), lower, x, y, d.Z_BEARING_TOP)
    return solids


def assembly() -> cq.Assembly:
    """The whole robot: White reaching over the board, Black at rest."""
    grey, white, dark, metal = (
        cq.Color(0.35, 0.35, 0.35),
        cq.Color(0.92, 0.94, 0.93),
        cq.Color(0.12, 0.12, 0.13),
        cq.Color(0.6, 0.6, 0.65),
    )
    out = cq.Assembly(name="chess_robot")
    surface = cq.Workplane("XY", origin=(0, 0, -d.SURFACE_T)).rect(d.SURFACE_W, d.SURFACE_H).extrude(d.SURFACE_T)
    board = (
        cq.Workplane("XY", origin=(0, 0, -d.SURFACE_T - d.BASEBOARD_T))
        .rect(d.BASEBOARD_W, d.BASEBOARD_H)
        .extrude(d.BASEBOARD_T)
    )
    out.add(board, name="baseboard", color=cq.Color(0.75, 0.62, 0.45)).add(surface, name="play_surface", color=grey)
    for name, turn, pose in (("white", 0, (-8, 81, 88)), ("black", 180, (-45, 0, 90))):
        location = cq.Location(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), turn)
        arm = cq.Assembly(name=name)
        arm.add(base().translate((0, -d.BASE_Y, 0)), name=f"{name}_base", color=dark)
        for part, solid in arm_solids(pose[0] + d.ARM.forward_angle_deg, *pose[1:]).items():
            shade = dark if part == "link_2" or "servo" in part else white if "link" in part else metal
            arm.add(solid.translate((0, -d.BASE_Y, 0)), name=f"{name}_{part}", color=shade)
        out.add(arm, name=name, loc=location)
    for sx in (-1, 1):
        post = cq.Workplane("XY", origin=(sx * d.POST_X, 0, -d.SURFACE_T)).rect(20, 20).extrude(d.CAMERA_H + 40)
        out.add(post, name=f"post_{'left' if sx < 0 else 'right'}", color=metal)
    beam = cq.Workplane("XY", origin=(0, 0, d.CAMERA_H + 34)).rect(2 * d.POST_X + 20, 20).extrude(20)
    return out.add(beam, name="beam", color=metal)


def for_printing(part: cq.Workplane, flip: bool) -> cq.Workplane:
    if flip:
        part = part.rotate((0, 0, 0), (1, 0, 0), 180)
    return part.translate((0, 0, -part.val().BoundingBox().zmin))


def main() -> None:
    (OUT / "stl").mkdir(exist_ok=True)
    (OUT / "step").mkdir(exist_ok=True)
    for name, (build, count, flip) in PARTS.items():
        part = build()
        solids = part.solids().vals()
        if len(solids) != 1 or not solids[0].isValid():
            raise SystemExit(f"{name}: expected one valid solid, got {len(solids)}")
        size = part.val().BoundingBox()
        cq.exporters.export(for_printing(part, flip), str(OUT / "stl" / f"{name}.stl"), tolerance=0.05, angularTolerance=0.2)
        cq.exporters.export(part, str(OUT / "step" / f"{name}.step"))
        print(f"{name:<14} x{count:<3} {size.xlen:6.1f} x {size.ylen:5.1f} x {size.zlen:5.1f} mm  {part.val().Volume() / 1000:6.1f} cm3")
    assembly().export(str(OUT / "step" / "assembly.step"))


if __name__ == "__main__":
    main()
