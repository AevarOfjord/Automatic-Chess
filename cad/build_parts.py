"""Build the printed parts and a posed assembly with CadQuery.

    pip install -r cad/requirements.txt
    python cad/build_parts.py            # writes cad/stl/*.stl and cad/step/*.step

Part frames: link parts have their first joint axis at x = y = 0 and point along +x,
with z = 0 at the play surface. STL files are turned and dropped onto the print bed.
"""

from __future__ import annotations

import math
from functools import partial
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


def joint_cut(x: float, along: int, joint: d.Joint = d.SMALL) -> cq.Workplane:
    """Everything removed for one bearing and servo. ``along`` is where the servo points."""
    cut = cylinder(joint.bore, d.Z_UPPER - 1, d.Z_BEARING_TOP, x)
    pocket_floor = d.Z_SERVO - d.SERVO_FLANGE_TO_BOSS - 1.5
    # The wide chamber closes sooner, so that it misses the servo's inserts.
    chamber_top = d.Z_HORN_BOTTOM + (2.0 if joint is d.SMALL else -0.9)
    cut = cut.union(cylinder(joint.lip, d.Z_BEARING_TOP - 1, chamber_top, x))
    # Close the round chamber at 45 degrees, so it prints without support inside.
    slope = joint.lip / 2 - d.SERVO_W / 2
    cone = (
        cq.Workplane("XY", origin=(x, 0, chamber_top))
        .circle(joint.lip / 2)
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
    pilot = circle_points(4, joint.screws, x)
    return cut.union(holes(pilot, 2.1, d.Z_UPPER - 1, d.Z_UPPER + 10))


def cable_slots(xs, z_top: float, half: float = d.LINK_HALF) -> cq.Workplane:
    """Pairs of slots through the top edges for cable ties."""
    cut = None
    for x in xs:
        tunnel = (
            cq.Workplane("XZ", origin=(x, half + 1, z_top - 5))
            .rect(4.5, 2.2)
            .extrude(2 * half + 2)
        )
        cut = tunnel if cut is None else cut.union(tunnel)
    return cut


def along_x(diameter: float, x0: float, x1: float, y: float, heights) -> cq.Workplane:
    """Round bars along x, at +y and -y and at each height."""
    return (
        cq.Workplane("YZ", origin=(x0, 0, 0))
        .pushPoints([(side * y, z) for side in (-1, 1) for z in heights])
        .circle(diameter / 2)
        .extrude(x1 - x0)
    )


def rods_1() -> cq.Workplane:
    """The four aluminium rods in link 1. Bought and cut, not printed."""
    return along_x(d.ROD_D, d.ROD_1_FROM, d.ROD_1_FROM + d.ROD_1_L, d.ROD_1_Y, d.ROD_1_Z)


def rods_2() -> cq.Workplane:
    """The four aluminium rods in link 2."""
    return along_x(d.ROD_D, d.ROD_2_FROM, d.ROD_2_FROM + d.ROD_2_L, d.ROD_2_Y, d.ROD_2_Z)


def link_1() -> cq.Workplane:
    half = d.UPPER_ARM_HALF
    body = box(0, d.L1, half, d.Z_UPPER, d.Z_SERVO)
    for x, joint in ((0.0, d.LARGE), (d.L1, d.SMALL)):
        body = body.union(cylinder(2 * joint.housing, d.Z_UPPER, d.Z_SERVO, x))
    body = body.cut(joint_cut(0, 1, d.LARGE)).cut(joint_cut(d.L1, -1))
    # The rods go in through the back of the shoulder housing, up to a closed end.
    end = d.ROD_1_FROM + d.ROD_1_L + 0.5
    body = body.cut(along_x(d.ROD_HOLE, -d.SHOULDER_R - 1, end, d.ROD_1_Y, d.ROD_1_Z))
    return body.cut(cable_slots((60, 100, 140), d.Z_SERVO, half))


def link_2() -> cq.Workplane:
    z0, z1 = d.Z_LOWER_BOTTOM, d.Z_LOWER_TOP
    body = box(0, d.L2, d.LOWER_HALF, z0, z1)
    for x in (0.0, d.L2):
        body = body.union(cylinder(2 * d.LOWER_HALF, z0, z1, x)).union(hub(x))
    body = body.cut(along_x(d.ROD_HOLE, -30, d.L2 + 30, d.ROD_2_Y, d.ROD_2_Z))
    for x in (0.0, d.L2):  # M3 x 50 countersunk screws from below, into the horn
        for px, py in circle_points(4, d.HORN_CIRCLE, x):
            sink = cq.Workplane("XY", origin=(px, py, z0)).circle(3.3).workplane(offset=1.8)
            body = body.cut(sink.circle(d.M3 / 2).loft())
            body = body.cut(cylinder(d.M3, z0 - 1, d.Z_BEARING_TOP + 1, px, py))
    return body


def hub(x: float, joint: d.Joint = d.SMALL) -> cq.Workplane:
    """Shoulder and boss that carry the two bearings' inner rings."""
    boss_top = d.Z_BEARING_TOP - 0.3  # the cap must press on the ring, not on the boss
    return cylinder(joint.collar, d.Z_LOWER_TOP, d.Z_BEARING_1, x).union(
        cylinder(joint.boss, d.Z_BEARING_1 - 0.01, boss_top, x)
    )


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
        .circle(d.POST_R + 4)
        .workplane(offset=4)
        .circle(d.POST_R)
        .loft()
    )
    body = plate.union(post).union(foot).union(hub(0, d.LARGE))
    top = d.Z_BEARING_TOP
    body = body.cut(holes(circle_points(4, d.HORN_CIRCLE), d.INSERT_D, top - 9, top + 1))
    clamps = circle_points(4, d.BASE_BOLT_CIRCLE, start_deg=0.0)
    body = body.cut(holes(clamps, 5.5, z0 - 1, top)).cut(holes(clamps, 9.5, top - 6.3, top + 1))
    bolts = [(sx * 43, y_mid + sy * 18) for sx in (-1, 1) for sy in (-1, 1)]
    body = body.cut(holes(bolts, 5.5, z0 - 1, z0 + d.BASE_PLATE_T + 1))
    # Notch on the edge that touches the play surface: line it up with x = 0.
    notch = cq.Workplane("XY", origin=(0, d.BASE_TO_SURFACE, z0 - 1)).polygon(4, 5).extrude(20)
    return body.cut(notch.intersect(box(-10, 10, 60, z0 - 1, z0 + d.BASE_PLATE_T + 1)))


def bearing_ring(joint: d.Joint = d.SMALL) -> cq.Workplane:
    ring = cylinder(2 * joint.housing - 0.5, 0, d.RING_T).cut(cylinder(joint.collar + 2.4, -1, 9))
    return ring.cut(holes(circle_points(4, joint.screws), 2.8, -1, 9))


def outer_spacer(joint: d.Joint = d.SMALL) -> cq.Workplane:
    return cylinder(joint.outer - 0.4, 0, d.BEARING_SPREAD).cut(
        cylinder(joint.outer - 4.4, -1, 20)
    )


def inner_spacer(joint: d.Joint = d.SMALL) -> cq.Workplane:
    # 0.1 mm shorter than the outer one: tightening the cap takes the play out.
    return cylinder(joint.inner + 4.0, 0, d.BEARING_SPREAD - 0.1).cut(
        cylinder(joint.inner + 0.3, -1, 20)
    )


def hub_cap(joint: d.Joint = d.SMALL) -> cq.Workplane:
    cap = cylinder(joint.collar - 1.0, 0, d.CAP_T)
    return cap.cut(holes(circle_points(4, d.HORN_CIRCLE), d.M3, -1, 9))


def magnet_shim() -> cq.Workplane:
    return cylinder(d.MAGNET_D, 0, d.SHIM_T).cut(cylinder(4, -1, 9))


def puck() -> cq.Workplane:
    body = cylinder(d.PUCK_D, 0, d.PUCK_H).edges().chamfer(0.4)
    return body.cut(cylinder(d.STEEL_D + 0.3, d.PUCK_H - d.STEEL_T - 0.1, 9))


def fit_gauge() -> cq.Workplane:
    """Print first: servo pocket and its screw holes, a bearing hole, a boss, a rod hole."""
    z0 = d.Z_BEARING_2
    body = box(-24, 42, d.LINK_HALF, z0, d.Z_SERVO).union(cylinder(2 * d.JOINT_R, z0, d.Z_SERVO))
    body = body.cut(joint_cut(0, 1)).translate((0, 0, -z0))
    boss = cylinder(d.SMALL.collar, 0, 3, 0, 48).union(cylinder(d.SMALL.boss, 0, 12, 0, 48))
    boss = boss.cut(holes([(x, y + 48) for x, y in circle_points(4, d.HORN_CIRCLE)], d.INSERT_D, 3, 13))
    rod = box(-12, 12, 6, 0, 12).cut(along_x(d.ROD_HOLE, -13, 13, 0, (6,))).translate((0, 68, 0))
    strip = cq.Workplane("XY", origin=(0, 46, 0)).rect(10, 52).extrude(3)
    boss = boss.union(strip.cut(cylinder(20, -1, 9, 0, 48)))
    return body.union(boss).union(rod)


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
    "bearing_ring": (bearing_ring, 4, False),
    "outer_spacer": (outer_spacer, 4, False),
    "inner_spacer": (inner_spacer, 4, False),
    "hub_cap": (hub_cap, 4, False),
    "shoulder_ring": (partial(bearing_ring, d.LARGE), 2, False),
    "shoulder_outer_spacer": (partial(outer_spacer, d.LARGE), 2, False),
    "shoulder_inner_spacer": (partial(inner_spacer, d.LARGE), 2, False),
    "shoulder_cap": (partial(hub_cap, d.LARGE), 2, False),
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


def bearings(joint: d.Joint = d.SMALL) -> cq.Workplane:
    out = None
    for z in (d.Z_BEARING_1, d.Z_BEARING_2):
        one = cylinder(joint.outer, z, z + d.BEARING_W).cut(cylinder(joint.inner, z - 1, z + 20))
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
        "link_1_rods": place(rods_1(), a1),
        "link_2_rods": place(rods_2(), a2, ex, ey),
        "link_3": place(link_3(), a3, wx, wy),
        "tool_head": place(tool_head(), a3, tx, ty),
        "magnet": place(magnet(), 0, tx, ty),
    }
    # name, x, y, angle of the servo body, angle of the hub below it
    joints = (("shoulder", 0, 0, a1, 0), ("elbow", ex, ey, a1 + 180, a2), ("wrist", wx, wy, a3, a2))
    for name, x, y, turned, lower in joints:
        size = d.LARGE if name == "shoulder" else d.SMALL
        solids[f"{name}_servo"] = place(servo(), turned, x, y)
        solids[f"{name}_horn"] = place(horn(), lower, x, y)
        solids[f"{name}_bearings"] = place(bearings(size), 0, x, y)
        solids[f"{name}_ring"] = place(bearing_ring(size), turned, x, y, d.Z_RING)
        solids[f"{name}_outer_spacer"] = place(outer_spacer(size), 0, x, y, d.Z_BEARING_1 + d.BEARING_W)
        solids[f"{name}_inner_spacer"] = place(inner_spacer(size), 0, x, y, d.Z_BEARING_1 + d.BEARING_W)
        solids[f"{name}_cap"] = place(hub_cap(size), lower, x, y, d.Z_BEARING_TOP)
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
            shade = metal
            if part == "link_2" or "servo" in part:
                shade = dark
            elif part in ("link_1", "link_3"):
                shade = white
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
