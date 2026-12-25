"""Writes the Partdown files of the two-arm lifting chess robot. usage: gen.py <root>
Every arm part is drawn at its real height: z = 0 is the top of the chess board."""
import json, sys
from pathlib import Path
P = Path(sys.argv[1]) / "project"; P.mkdir(exist_ok=True)
def w(n, t): (P / n).write_text(t.strip() + "\n")
IV, RD, BR, STEEL, DARK = "#efe7d3", "#a5302b", "#d6a13c", "#b9bdc4", "#3c4047"
L, YB = 195, 225
PR = '''  made by print(walls: 4, infill: 30)
  or made by print(process: "SLS"), material "PA12"'''
def F(n, o, z="[0, 0, 1]", x="[1, 0, 0]"): return f"  frame {n} = place(origin: {o}, z: {z}, x: {x})\n"
PR5 = PR.replace('walls: 4', 'walls: 5')
def printed(name, title, body, frames, color=IV, made=PR, red=True, extra=""):
    w(name + ".part.txt", f'partdown 2\npart "{title}" {{\n  material "PETG"\n  color "{color}"\n{made}\n{body}\n{frames}{extra}}}')
    if red:
        w(name + "_red.part.txt", f'partdown 2\npart "{title}, red" {{\n  material "PETG"\n  color "{RD}"\n{made}\n  // The same shape as the ivory arm\'s part\n  body = import("{name}.part")\n{frames}}}')

# ---------------------------------------------------------------- column
R45 = 0.70711
ring4 = lambda r, z: [f"[{x*r*R45:.2f}, {y*r*R45:.2f}, {z}]" for x, y in ((1,1),(-1,1),(-1,-1),(1,-1))]
FS = lambda n, l, z="[0, 0, 1]", x="[1, 0, 0]": "".join(F(f"{n}_{i}", o, z, x) for i, o in enumerate(l))
printed("column", "Shoulder column", '''
  // Turned like the foot of a chess piece. It stands on the base board at z = -12
  sketch half on xz {
    half = path([0, -12], line([58, -12]), line([58, -6]), arc([50, 2], center: [50, -6], way: ccw), line([48, 2]), line([48, 5]), spline([[44, 14], [42, 30], [42, 52]]), line([40, 54.5]), spline([[32, 61], [28, 71], [27, 82]]), line([29, 85]), line([29, 87.5]), line([27.5, 89]), line([0, 89]))
  }
  body = revolve(half, axis: y)
  // Two 6805 bearings, 24 mm apart, on a ledge at z = 58
  sketch bore_plan on xy(89) { bore = circle(d: 37.1) }
  bore = cut(bore_plan, depth: 31)
  sketch relief_plan on xy(89) { relief = circle(d: 33.4) }
  relief = cut(relief_plan, depth: 32.8)
  sketch horn_plan on xy(89) { horn_hole = circle(d: 22) }
  horn_hole = cut(horn_plan, depth: 40)
  // Servo pocket, open below. The shaft sits 10.1 mm from the servo's end, as in the maker's drawing
  sketch pocket_plan on xy(52) { pocket = rect(45.9, 25.3, center: [-12.5, 0], corner: 1) }
  pocket = cut(pocket_plan, depth: 70)
  // Two M2 x 8 screws into the servo's own holes
  sketch heads_plan on xy(60) { heads = repeat(circle(d: 4.4), at: [[-8.3, 10.25], [-8.3, -10.25]]) }
  heads = cut(heads_plan, depth: 5.5)
  sketch m2_plan on xy(60) { m2 = repeat(circle(d: 2.3), at: [[-8.3, 10.25], [-8.3, -10.25]]) }
  m2 = cut(m2_plan, depth: 9)
  // Cables come up through the base board and leave here for the arm
  cable_way = cut(along: [[0, -62, 10], [0, 0, 10]], d: 8.4)
  // Four M5 bolts hold the column on the base board
  bolts = hole(body.bottom, at: ring(center: [0, 0], d: 104, count: 4, start: 45 deg), d: 5.4)
  sketch spots_plan on xy(12) { spots = repeat(circle(d: 10), at: ring(center: [0, 0], d: 104, count: 4, start: 45 deg)) }
  spots = cut(spots_plan, depth: 17)
''', F("foot", "[0, 0, -12]") + F("shoulder", "[0, 0, 0]") + F("servo", "[0, 0, 52]") + F("bearing_a", "[0, 0, 58]") + F("bearing_b", "[0, 0, 82]") + FS("bolt", ring4(52, -5)) + FS("m2", ["[-8.3, 10.25, 54.5]", "[-8.3, -10.25, 54.5]"]) + F("print_bed", "[0, 0, -12]", "[0, 0, -1]"))

printed("hub", "Shoulder hub", '''
  // Turns in the column's two bearings. Its flange carries the arm
  sketch plan on xy(56.6) { hub = circle(d: 24.95) }
  hub = extrude(plan, 33.9)
  // Its nose reaches down through the ledge to the servo's horn, 0.1 mm above it
  sketch nose_plan on xy(53.2) { nose = circle(d: 20) }
  nose = extrude(nose_plan, 3.6)
  sketch seat_plan on xy(89) { seat = circle(d: 30) }
  seat = extrude(seat_plan, 2)
  sketch flange_plan on xy(89.6) { flange = circle(d: 56) }
  flange = extrude(flange_plan, 8.4)
  rim = chamfer(edges(flange.bottom, flange.sides), 1.5)
  // Four M3 x 12 screws clamp it on the servo's horn
  horn_screws = hole(flange.top, at: ring(center: [0, 0], d: 14, count: 4, start: 45 deg), d: 3.4, counterbore_d: 6.2, counterbore_depth: 36.4)
  // Room for the head of the screw in the middle of the horn
  sketch middle_plan on xy(55.8) { middle = circle(d: 7) }
  middle = cut(middle_plan, depth: 4)
  // Four M4 x 20 screws from the arm cut their own thread here
  arm_screws = hole(flange.top, at: ring(center: [0, 0], d: 40, count: 4, start: 45 deg), d: 3.6)
''', F("top", "[0, 0, 98]") + F("horn", "[0, 0, 53.125]") + FS("horn_screw", ring4(7, 61.6)) + F("print_bed", "[0, 0, 98]"), color=BR, red=False, made='''  made by print(walls: 5, infill: 60)
  or made by print(process: "SLS"), material "PA12"''')

# ---------------------------------------------------------------- upper arm (link 1)
TX = [(7, 16.6), (-33, 16.6), (-33, -16.6), (7, -16.6)]
printed("upper", "Upper arm", f'''
  // A solid root: the hub's flange clamps to its underside
  sketch plan on xy(98) {{
    outline = round(circle(d: 68) + circle(d: 62, center: [{L}, 0]) + rect({L}, 58, center: [{L/2}, 0]) + slot(from: [0, 0], to: [{L*.45:g}, 0], width: 66, end_width: 58) + slot(from: [{L}, 0], to: [{L*.58:g}, 0], width: 61, end_width: 58), 14)
  }}
  beam = extrude(plan, 29)
  soft_top = fillet(edges(beam.top, beam.sides), 4)
  soft_bottom = chamfer(edges(beam.bottom, beam.sides), 1.5)
  // Bed for the brass inlay, which hides the screws and the cable
  sketch bed_plan on beam.top {{ bed = circle(d: 52) + slot(from: [0, 0], to: [{L-62}, 0], width: 18) }}
  inlay_bed = cut(bed_plan, depth: 2)
  sketch channel_plan on xy(127) {{ channel = slot(from: [0, 0], to: [{L-62}, 0], width: 11) }}
  channel = cut(channel_plan, depth: 10.5)
  sketch head_plan on xy(127) {{ heads = repeat(circle(d: 7.8), at: ring(center: [0, 0], d: 40, count: 4, start: 45 deg)) }}
  heads = cut(head_plan, depth: 17)
  sketch m4_plan on xy(127) {{ m4 = repeat(circle(d: 4.4), at: ring(center: [0, 0], d: 40, count: 4, start: 45 deg)) }}
  m4 = cut(m4_plan)
  // Housing for the elbow servo, which stands on top with its shaft down
  sketch turret_plan on xy(110) {{ turret = slot(from: [{L}, 0], to: [{L-26}, 0], width: 46) }}
  turret = extrude(turret_plan, 57)
  turret_foot = fillet(edges(turret.sides, beam.top, concave), 4)
  sketch servo_plan on xy(167) {{ servo_pocket = rect(45.9, 25.3, center: [{L-12.5}, 0], corner: 1) }}
  servo_pocket = cut(servo_plan, depth: 39)
  sketch groove_plan on xy(167) {{ groove = rect(9, 9, center: [{L-37}, 0]) }}
  cable_groove = cut(groove_plan, depth: 52)
  // The channel goes on under a 2 mm skin, into the servo's housing
  sketch tunnel_plan on xy(125) {{ tunnel = rect(26, 9, center: [{L-50}, 0]) }}
  tunnel = cut(tunnel_plan, depth: 8.5)
  // Two 6805 bearings go in from below, against a ledge that slopes so it prints without supports
  sketch elbow_bore_plan on beam.bottom {{ elbow_bore = circle(d: 37.1, center: [{L}, 0]) }}
  elbow_bore = cut(elbow_bore_plan, depth: 23)
  sketch cone_plan on xz {{ cone = polygon([[{L}, 120.5], [{L+16.8}, 120.5], [{L+16.8}, 121], [{L+11}, 126.8], [{L+11}, 129], [{L}, 129]]) }}
  cone = cut(cone_plan, axis: y, at: {L})
  // Two M2 x 8 screws into the servo's own holes
  sketch m2h_plan on beam.bottom {{ m2h = repeat(circle(d: 4.4), at: [[{L-8.3}, 10.25], [{L-8.3}, -10.25]]) }}
  m2_heads = cut(m2h_plan, depth: 27)
  sketch m2_plan on beam.bottom {{ m2 = repeat(circle(d: 2.3), at: [[{L-8.3}, 10.25], [{L-8.3}, -10.25]]) }}
  m2 = cut(m2_plan, depth: 32)
  sketch cap_plan on xy(167) {{ cap_holes = repeat(circle(d: 2.6), at: {"[" + ", ".join(f"[{L+x}, {y}]" for x, y in TX) + "]"}) }}
  cap_holes = cut(cap_plan, depth: 11)
''', F("shoulder", "[0, 0, 0]") + F("elbow", f"[{L}, 0, 0]") + F("bearing_a", f"[{L}, 0, 114]") + F("bearing_b", f"[{L}, 0, 100]") + F("servo", f"[{L}, 0, 128]", "[0, 0, -1]") + F("cap", f"[{L}, 0, 167]") + F("inlay", "[0, 0, 127]") + F("hub", "[0, 0, 98]") + FS("arm_screw", ring4(20, 110)) + FS("m2", [f"[{L-8.3}, 10.25, 125]", f"[{L-8.3}, -10.25, 125]"], "[0, 0, -1]") + F("print_bed", "[0, 0, 98]", "[0, 0, -1]"), made=PR.replace("walls: 4, infill: 30", "walls: 6, infill: 100"))
printed("inlay", "Arm inlay", f'''
  // Presses in flush over the screws and the cable
  sketch plan on xy {{ plate = circle(d: 51.6) + slot(from: [0, 0], to: [{L-62}, 0], width: 17.6) - circle(d: 9) }}
  plate = extrude(plan, 2, down: true)
  sketch rib_plan on xy(-2) {{ ribs = repeat(rect(16, 1.6), at: [[45, 4.6], [45, -4.6], [105, 4.6], [105, -4.6]]) }}
  ribs = extrude(rib_plan, 4, down: true)
''', F("seat", "[0, 0, 0]") + F("print_bed", "[0, 0, 0]"), color=BR, red=False)
CAP = 13   # tall enough for the servo's plugs, which stand up out of it
printed("elbow_cap", "Elbow cap", f'''
  // Closes the servo housing over the servo's plugs. The cable leaves on the elbow's own axis
  sketch plan on xy {{ cap = slot(from: [0, 0], to: [-26, 0], width: 46) }}
  cap = extrude(plan, {CAP})
  rim = chamfer(edges(cap.top, cap.sides), 1.5)
  // This rim reaches down beside the servo, which it keeps from lifting
  sketch lug_plan on xy {{ lug = rect(45, 24.6, center: [-12.5, 0], corner: 1) }}
  lug = extrude(lug_plan, 3.9, down: true)
  sketch room_plan on xy(9.5) {{ room = rect(49.75, 21.4, center: [-17.125, 0], corner: 2) }}
  room = cut(room_plan, depth: 9.5)
  sketch lug_room_plan on xy(0.1) {{ lug_room = rect(40.5, 21.4, center: [-12.5, 0], corner: 2) + rect(6, 9.6, center: [-34, 0]) }}
  lug_room = cut(lug_room_plan, depth: 5)
  // Four M3 x 8 socket screws
  screws = hole(cap.top, at: {"[" + ", ".join(f"[{x}, {y}]" for x, y in TX) + "]"}, d: 3.3, counterbore_d: 6.2, counterbore_depth: 9.5)
  sketch way_plan on cap.top {{ way = circle(d: 8.4) }}
  cable_way = cut(way_plan)
''', F("seat", "[0, 0, 0]") + FS("screw", [f"[{x}, {y}, {CAP-9.5}]" for x, y in TX]) + F("print_bed", f"[0, 0, {CAP}]"))

# ---------------------------------------------------------------- forearm (link 2). A = the lift servo's shaft
A = L - 73
EAR, SP = 33, 19   # the small servo's ear slot, and its plate's screws from the middle of its case
printed("forearm", "Forearm", f'''
  sketch plan on xy(62) {{
    outline = round(circle(d: 58) + slot(from: [0, 0], to: [{L-84}, 0], width: 52, end_width: 38) + rect(80, 38, center: [{L-104}, 0]), 8) - rect(60, 80, center: [{L-34}, 0])
  }}
  beam = extrude(plan, 34)
  soft_top = fillet(edges(beam.top, beam.side(outline)), 4)
  soft_bottom = chamfer(edges(beam.bottom, beam.sides), 1.5)
  // The hub that turns in the upper arm's two bearings
  sketch collar_plan on xy(95) {{ collar = circle(d: 30) }}
  collar = extrude(collar_plan, 4.9)
  sketch hub_plan on xy(95) {{ hub = circle(d: 24.95) }}
  hub = extrude(hub_plan, 27.8)
  // Its nose reaches up through the ledge to the servo's horn, 0.1 mm below it
  sketch nose_plan on xy(122) {{ nose = circle(d: 20) }}
  nose = extrude(nose_plan, 4.775)
  // Four M3 x 12 screws clamp it on the servo's horn
  horn_screws = hole(beam.bottom, at: ring(center: [0, 0], d: 14, count: 4, start: 45 deg), d: 3.4, counterbore_d: 6.2, counterbore_depth: 56.4)
  // Room for the head of the screw in the middle of the horn
  sketch middle_plan on xy(128) {{ middle = circle(d: 7) }}
  middle = cut(middle_plan, depth: 3.825)
  sketch plug_plan on beam.bottom {{ plug_bed = circle(d: 24) }}
  plug_bed = cut(plug_plan, depth: 2)
  // The tower that carries the lift's rail, with five M3 x 10 screws
  sketch tower_plan on xy(62) {{ tower = rect(8, 20.6, center: [{L-60}, -1.5]) }}
  tower = extrude(tower_plan, 100)
  // Block for the lift servo, whose shaft points to +Y
  sketch saddle_plan on xy(90) {{ saddle = rect(46, 26.8, center: [{L-81}, -4.6], corner: 5) }}
  saddle = extrude(saddle_plan, 56)
  saddle_rim = chamfer(edges(saddle.top, saddle.sides), 2)
  sketch rail_plan on yz({L-56}) {{ rail_holes = repeat(circle(d: 2.6), at: [[0, 72], [0, 92], [0, 112], [0, 132], [0, 152]]) }}
  rail_holes = cut(rail_plan, depth: 7.5)
  // The small servo drops in up to its ears, and a plate holds it there
  sketch lift_pocket_plan on xz(11) {{ lift_pocket = rect(23.7, 12.5, center: [{A-5.6:g}, 125], corner: 0.5) }}
  lift_pocket = cut(lift_pocket_plan, depth: 19.8)
  sketch ear_plan on xz(-1.3) {{ ears = rect({EAR}, 12.5, center: [{A-5.6:g}, 125], corner: 0.5) }}
  ears = cut(ear_plan, depth: 7.5)
  // Room behind the servo for the leads' solder joints, reached from the side through a window with a cover
  sketch lead_plan on xz(20) {{ lead = rect(19.5, 10, center: [{A-5.85:g}, 125]) }}
  lead_room = cut(lead_plan, depth: 12)
  sketch window_plan on xz(20) {{ window = rect(28.8, 13, center: [{A-3.25:g}, 125], corner: 1) }}
  window = cut(window_plan, depth: 4)
  sketch cover_plan on xz(20) {{ cover_hole = circle(d: 2.6, center: [{A+7.4:g}, 125]) }}
  cover_hole = cut(cover_plan, depth: 11)
  sketch m3_plan on xz(0.2) {{ m3 = repeat(circle(d: 2.6), at: [[{A-5.6-SP:g}, 125], [{A-5.6+SP:g}, 125], [{A-15.5:g}, 110], [{A-15.5:g}, 140]]) }}
  m3 = cut(m3_plan, depth: 9)
  // The elbow's cable comes in on top. The gripper's lead goes out at the side, behind the servo
  cable_way = cut(along: [[{L-97}, -7, 150], [{L-97}, -7, 125], [{L-88}, -13.2, 125]], d: 8.2, bend: 0)
  lead_way = cut(along: [[{A}, -13.15, 124], [{A}, -13.15, 138], [{A}, -24, 138]], d: 3.9, bend: 0)
''', F("elbow", "[0, 0, 0]") + F("lift", f"[{L}, 0, 0]") + F("rail", f"[{L-56}, 0, 62]", "[1, 0, 0]", "[0, 0, 1]") + F("lift_servo", f"[{A}, 8.8, 125]", "[0, 1, 0]", "[-1, 0, 0]") + F("pinion", f"[{A}, 15, 125]", "[0, 1, 0]", "[-1, 0, 0]") + F("plug", "[0, 0, 62]", "[0, 0, -1]") + F("horn", "[0, 0, 126.875]", "[0, 0, -1]") + FS("horn_screw", ring4(7, 118.4), "[0, 0, -1]") + F("cover", f"[{A-3.25:g}, -18, 125]", "[0, -1, 0]", "[1, 0, 0]") + FS("splice", [f"[{A-12.5:g}, -13.2, {125+3.25*k:g}]" for k in (-1, 0, 1)], "[1, 0, 0]", "[0, 0, 1]") + F("print_bed", "[0, 0, 62]", "[0, 0, -1]"))
printed("plug", "Elbow plug", '''
  sketch plan on xy { plug = circle(d: 23.8) }
  plug = extrude(plan, 2, down: true)
  rim = chamfer(edges(plug.top, plug.sides), 0.5)
''', F("seat", "[0, 0, 0]") + F("print_bed", "[0, 0, 0]"), color=BR, red=False)
printed("joint_cover", "Cable joint cover", '''
  // Lies flush in the forearm's side, over the small servos' solder joints
  sketch plan on xy(-0.1) { cover = rect(28.4, 12.6, corner: 1) }
  cover = extrude(plan, 1.8, down: true)
  screw_hole = hole(cover.top, at: [[10.65, 0]], d: 3.3, countersink_d: 5.8)
''', F("seat", "[0, 0, 0]") + F("screw", "[10.65, 0, -0.1]") + F("print_bed", "[0, 0, -1.9]", "[0, 0, -1]"), color=BR, red=False)
printed("servo_plate", "Servo plate", '''
  // Holds a small bus servo in its pocket by the rim of its case
  sketch plan on xy {  plate = rect(44, 13, center: [5.6, 0], corner: 3) - circle(d: 9.8)  }
  plate = extrude(plan, 2)
  screws = hole(plate.top, at: [[24.6, 0], [-13.4, 0]], d: 3.2, countersink_d: 5.6)
''', F("seat", "[0, 0, 0]") + F("screw_0", "[24.6, 0, 2]") + F("screw_1", "[-13.4, 0, 2]") + F("print_bed", "[0, 0, 0]", "[0, 0, -1]"), color=BR, red=False)
printed("gear_cover", "Gear cover", '''
  // Keeps fingers and cables out of the lift's gear
  sketch plan on xy { shell = circle(d: 33) + slot(from: [6, 6], to: [15.5, 15], width: 8) + slot(from: [6, -6], to: [15.5, -15], width: 8) }
  shell = extrude(plan, 3)
  sketch drum_plan on xy { drum = circle(d: 33) }
  drum = extrude(drum_plan, 15.4)
  rim = chamfer(edges(drum.top, drum.sides), 1.5)
  sketch room_plan on xy(13.4) { room = circle(d: 28) + rect(20, 50, center: [-17, 0]) }
  room = cut(room_plan, depth: 13.4)
  sketch open_plan on drum.top { open = rect(20, 50, center: [-17, 0]) }
  open = cut(open_plan)
  sketch notch_plan on xy(2.3) { notch = rect(24, 13.8, center: [18, 0]) }
  notch = cut(notch_plan, depth: 3)
  sketch dish_plan on drum.top { dish = circle(d: 22) }
  dish = cut(dish_plan, depth: 0.6)
  screws = hole(shell.top, at: [[15.5, 15], [15.5, -15]], d: 3.3, countersink_d: 5.8)
''', F("seat", "[0, 0, 0]") + F("screw_0", "[15.5, 15, 3]") + F("screw_1", "[15.5, -15, 3]") + F("print_bed", "[0, 0, 0]", "[0, 0, -1]"))

# ---------------------------------------------------------------- lift head. x is measured from the fingers' gears; the grip centre is at x = 6
FP = [(-14.5, 91.3), (15.5, 91.3), (15.5, 56.5), (0.5, 56.5)]
CH = [(-7.5, 76), (-7.5, 86), (7.5, 76), (7.5, 86)]
P2 = lambda l: "[" + ", ".join(f"[{a:g}, {b:g}]" for a, b in l) + "]"
printed("head", "Lift head", f'''
  // Bolts to the carriage with four M3 x 12 screws, reached from the front
  sketch plate_plan on yz(-40) {{ plate = rect(38, 41, center: [0, 80.5], corner: 4) }}
  plate = extrude(plate_plan, 6)
  sketch box_plan on yz(-35) {{ box = rect(36.5, 42.5, center: [0.75, 74.25], corner: 4) }}
  box = extrude(box_plan, 28)
  sketch pocket_plan on yz(-7) {{ pocket = rect(12.5, 23.7, center: [-9, 71.6], corner: 0.5) }}
  pocket = cut(pocket_plan, depth: 19.8)
  sketch ear_plan on yz(-7) {{ ears = rect(12.5, {EAR}, center: [-9, 71.6], corner: 0.5) }}
  ears = cut(ear_plan, depth: 7.5)
  sketch access_plan on yz(-7) {{ access = slot(from: [7.5, 76], to: [7.5, 86], width: 6.4) + slot(from: [-7.5, 76], to: [-7.5, 86], width: 6.4) }}
  access = cut(access_plan, depth: 27.5)
  sketch screw_plan on yz(-7) {{ carriage_screws = repeat(circle(d: 3.4), at: {P2(CH)}) }}
  carriage_screws = cut(screw_plan, depth: 35)
  sketch face_plan on yz(-7) {{ face_holes = repeat(circle(d: 2.6), at: {P2(FP)}) }}
  face_holes = cut(face_plan, depth: 9)
  // The gripper servo's lead climbs behind it and leaves on top
  sketch lead_plan on yz(-7) {{ lead = rect(5, 26, center: [-9.5, 74]) }}
  lead_room = cut(lead_plan, depth: 24.5)
  lead_way = cut(along: [[-28.5, -8.5, 84], [-28.5, -8.5, 100]], d: 4.4)
  // The rack that the lift servo's pinion drives, on a fin behind the plate
  sketch fin_plan on xy(64) {{ fin = rect(17, 7, center: [-44.5, 15.5]) }}
  fin = extrude(fin_plan, 71)
  sketch rack_plan on xz(-11) {{
    slot_shape = polygon([[-56.3, 64.2], [-53.75, 65.15], [-53.75, 66.05], [-56.3, 67]])
    slots = repeat(slot_shape, at: plot(i, from: 0, to: 22, count: 23, at: [0, i * pi - 1.86]))
  }}
  sketch tip_plan on xy(64) {{ tips = rect(3.5, 7, center: [-54.2, 15.5]) }}
  tips = extrude(tip_plan, 71)
  rack = cut(rack_plan, depth: 20)
  sketch guard_plan on xz(-13) {{ guard_holes = repeat(circle(d: 2.6), at: [[-44.5, 76], [-44.5, 124]]) }}
  guard_holes = cut(guard_plan, depth: 6)
  // An M4 x 16 screw is the second finger's axle
  sketch boss_plan on yz(-7) {{ boss = circle(d: 8, center: [9, 66]) }}
  boss = extrude(boss_plan, 2.6)
  sketch axle_plan on yz(-4.4) {{ axle_hole = circle(d: 3.6, center: [9, 66]) }}
  axle_hole = cut(axle_plan, depth: 14)
''', F("slide", "[6, 0, 0]") + F("carriage", "[-40, 0, 81]", "[1, 0, 0]", "[0, 0, 1]") + F("servo", "[-7, -9, 66]", "[1, 0, 0]", "[0, 0, 1]") + F("finger_a", "[0, -9, 66]", "[-1, 0, 0]", "[0, 0, 1]") + F("finger_b", "[0, 9, 66]", "[1, 0, 0]", "[0, 0, 1]") + F("axle", "[4.4, 9, 66]", "[1, 0, 0]", "[0, 0, 1]") + F("face", "[-7, 0, 0]") + FS("carriage_screw", [f"[-34.5, {y}, {z}]" for y, z in CH], "[1, 0, 0]", "[0, 0, 1]") + F("rack_side", "[-44.5, 19, 64]", "[0, 1, 0]", "[1, 0, 0]") + F("print_bed", "[-20, 19, 77]", "[0, 1, 0]"))
HOOD = "round(polygon([[-25, 53], [25, 53], [22, 83], [19, 95.5], [-17.5, 95.5], [-22, 83]]), 3)"
printed("face_plate", "Head face plate", f'''
  // Holds the gripper's servo, closes the front of the head and backs the gripper's cover
  sketch plan on yz {{ plate = {HOOD} - circle(d: 9.8, center: [-9, 66]) - circle(d: 8.5, center: [9, 66]) }}
  plate = extrude(plan, 2)
  // The two lower screws hold the plate. The two upper ones also hold the cover
  sketch cs_plan on yz(2) {{ cs = repeat(circle(d: 5.8), at: {P2(FP[2:])}) }}
  heads = cut(cs_plan, depth: 1.5, draft: 40 deg)
  sketch hole_plan on yz(2) {{ holes = repeat(circle(d: 3.3), at: {P2(FP)}) }}
  holes = cut(hole_plan)
''', F("seat", "[0, 0, 0]") + F("cover", "[2, 0, 0]") + FS("screw", [f"[2, {y}, {z}]" for y, z in FP], "[1, 0, 0]", "[0, 0, 1]") + F("print_bed", "[0, 0.75, 73.5]", "[-1, 0, 0]", "[0, 0, 1]"))
printed("gripper_cover", "Gripper cover", f'''
  // Encloses the fingers' gears and the axle screw. Only the fingers show, below it
  sketch plan on yz {{ outline = {HOOD} }}
  hood = extrude(plan, 16)
  rim = chamfer(edges(hood.top), 1)
  // The brow slopes back to the two screws
  sketch brow_plan on xz(40) {{ brow = polygon([[2, 97], [2, 95.4], [16, 80.5], [17, 80.5], [17, 97]]) }}
  brow = cut(brow_plan, depth: 80)
  // Room for the gears, open below
  sketch room_plan on yz(14.4) {{ room = slot(from: [-9, 66], to: [9, 66], width: 23) + polygon([[-20.5, 66], [-23.6, 50], [23.6, 50], [20.5, 66]]) }}
  room = cut(room_plan, depth: 14.4)
  // The sides end higher, so the fingers can swing open
  sketch sides_plan on yz(14.4) {{ sides = rect(60, 20, center: [0, 47]) }}
  sides = cut(sides_plan, depth: 14.4)
  sketch bore_plan on yz(16) {{ bores = repeat(circle(d: 6.6), at: {P2(FP[:2])}) }}
  bores = cut(bore_plan, depth: 14)
  sketch cs_plan on yz(2) {{ cs = repeat(circle(d: 5.8), at: {P2(FP[:2])}) }}
  heads = cut(cs_plan, depth: 1.5, draft: 40 deg)
  sketch hole_plan on yz(2) {{ holes = repeat(circle(d: 3.3), at: {P2(FP[:2])}) }}
  holes = cut(hole_plan)
''', F("seat", "[0, 0, 0]") + FS("screw", [f"[2, {y}, {z}]" for y, z in FP[:2]], "[1, 0, 0]", "[0, 0, 1]") + F("print_bed", "[16, 0, 66]", "[1, 0, 0]", "[0, 0, 1]"))
printed("rack_guard", "Rack guard", '''
  // Covers the side of the lift's rack. The gear runs behind its lip
  sketch plan on xy { guard = rect(20.6, 71, center: [-1.8, -35.5], corner: 1.5) }
  guard = extrude(plan, 4.2)
  rim = chamfer(edges(guard.top, guard.sides), 1)
  sketch lip_plan on xy(2.6) { lip = rect(4, 80, center: [-10.8, -35.5]) }
  lip = cut(lip_plan, depth: 2.6)
  screws = hole(guard.top, at: [[0, -12], [0, -60]], d: 3.3, countersink_d: 5.8)
''', F("seat", "[0, 0, 0]") + F("screw_0", "[0, -12, 4.2]") + F("screw_1", "[0, -60, 4.2]") + F("print_bed", "[0, -35, 4.2]"))

# ---------------------------------------------------------------- fingers
HORN = "  // Sits on the servo's own round horn\n  sketch horn_plan on yz(-2.2) { horn = circle(d: 13.4) }\n  horn = cut(horn_plan, depth: 4)\n"
def finger(name, title, s, turn):
    # s = +1: finger at y = -9 reaching toward +y. Local origin is its gear's axis
    pt = lambda *p: "[" + ", ".join(f"[{s*a:g}, {b:g}]" for a, b in p) + "]"
    c = lambda y: f"{s*y:g}"
    printed(name, title, f'''
  // Geared to the other finger, so that both open alike
  sketch gear_plan on yz(-4) {{ wheel = gear(18, module: 1, turn: {turn}, backlash: 0.15) - circle(d: {5.2 if s > 0 else 4.3}) }}
  wheel = extrude(gear_plan, 8)
  sketch arm_plan on yz(-4) {{ arm = round(polygon({pt((-6,-5),(4,-6),(3.5,-14),(-0.5,-20),(5.5,-25),(5.5,-33),(-3,-33),(-7,-24),(-7.5,-12))}), 2) - circle(d: 8) }}
  arm = extrude(arm_plan, 8)
  // The wide tip lets a knob be up to 4 mm out of line
  sketch tip_plan on yz(-4) {{ tip = polygon({pt((-2.5,-34),(8.4,-34),(8.4,-23),(-2.5,-23))}, corner: 1) }}
  tip = extrude(tip_plan, 20)
  // V that draws the knob to the middle, then the knob's seat above a ledge
  sketch vee_plan on xy(-23) {{ vee = polygon([[-3.4, {c(9)}], [2.6, {c(4.4)}], [9.4, {c(4.4)}], [15.4, {c(9)}]]) }}
  vee = cut(vee_plan, depth: 7.2)
  sketch neck_plan on xy(-23) {{ neck = polygon([[-3, {c(9)}], [4, {c(6.2)}], [8, {c(6.2)}], [15, {c(9)}]]) }}
  neck = cut(neck_plan, depth: 12)
  sketch seat_plan on xy(-23) {{ seat = circle(r: 5.2, center: [6, {c(9)}]) }}
  seat = cut(seat_plan, depth: 7.2)
{HORN if s > 0 else ""}''', F("print_bed", "[-4, 0, -10]", "[-1, 0, 0]", "[0, 0, 1]") + F("axis", "[0, 0, 0]", "[-1, 0, 0]" if s > 0 else "[1, 0, 0]", "[0, 0, 1]"), color=BR, red=False, made='''  made by print(walls: 4, infill: 60)
  or made by print(process: "SLS"), material "PA12"''')
finger("finger_a", "Finger, driven", 1, "0 deg")
finger("finger_b", "Finger, geared", -1, "170 deg")

w("pinion.part.txt", f'''
partdown 2
part "Lift pinion" {{
  param teeth: count = 24 in 22..26 "Teeth"
  material "PETG"
  color "{BR}"
  made by print(walls: 4, infill: 100)
  or made by print(process: "SLS"), material "PA12"
  // One turn lifts 75.4 mm, so 55 mm takes 263 of the servo's 300 degrees
  sketch plan on xy {{ wheel = gear(teeth, module: 1, backlash: 0.15, turn: 7.5 deg) - circle(d: 5.2) }}
  wheel = extrude(plan, 9, from: -3.2)
  // Sits on the servo's own round horn
  sketch horn_plan on xy(-1.4) {{ horn = circle(d: 13.4) }}
  horn = cut(horn_plan, depth: 4)
{F("axis", "[0, 0, 0]")}{F("print_bed", "[0, 0, 5.8]")}}}''')

# ---------------------------------------------------------------- bought parts
w("servo_big.part.txt", f'''
partdown 2
part "Bus servo ST3215" {{
  material "PA12"
  color "{DARK}"
  mass 55 g
  bought
  designation "Waveshare ST3215, 12 V version (Feetech STS3215)"
  // From the maker's figures: 45.22 x 24.72 x 35 mm, 32 mm at the screw holes, shaft 10.11 mm from the end
  sketch case_plan on xy(-1.5) {{ case = rect(45.22, 24.72, center: [-12.5, 0], corner: 2) }}
  case = extrude(case_plan, 32, down: true)
  sketch label_plan on xy {{ label = rect(15, 17, center: [-22.5, 0], corner: 1) }}
  label = extrude(label_plan, 1.5, down: true)
  color label.top "#d9dce0"
  sketch under_plan on xy(-35) {{ under = circle(d: 20) }}
  under = extrude(under_plan, 1.5)
  sketch seam_plan on xy(-9) {{ seam = rect(60, 40, center: [-12, 0]) - rect(44.6, 24.1, center: [-12.5, 0], corner: 1.6) }}
  seam = cut(seam_plan, depth: 0.4)
  sketch seam_b_plan on xy(-27) {{ seam_b = rect(60, 40, center: [-12, 0]) - rect(44.6, 24.1, center: [-12.5, 0], corner: 1.6) }}
  seam_b = cut(seam_b_plan, depth: 0.4)
  sketch dish_plan on xy {{ dish = circle(d: 21.4) }}
  dish = cut(dish_plan, depth: 4.5)
  // M2 screw holes, 20.7 x 20.5 mm on top and 24.45 x 20.5 mm below
  sketch top_plan on xy(-1.5) {{ top_holes = repeat(circle(d: 1.7), at: [[-8.3, 10.25], [-8.3, -10.25], [-29, 10.25], [-29, -10.25]]) }}
  top_holes = cut(top_plan, depth: 5)
  sketch low_plan on xy(-28.5) {{ low_holes = repeat(circle(d: 1.7), at: [[-8.3, 10.25], [-8.3, -10.25], [-32.75, 10.25], [-32.75, -10.25]]) }}
  low_holes = cut(low_plan, depth: 5)
  // rough: two 3-pin sockets in the bottom face. Their place is a guess
  sketch sockets_plan on xy(-29.5) {{ sockets = repeat(rect(4.3, 10.2), at: [[-26, 5.3], [-26, -5.3]]) }}
  sockets = cut(sockets_plan, depth: 4)
  color sockets "#efe9da"
  sketch pins_plan on xy(-29.5) {{ pins = repeat(rect(0.64, 0.64), at: [[-26, 2.8], [-26, 5.3], [-26, 7.8], [-26, -2.8], [-26, -5.3], [-26, -7.8]]) }}
  pins = extrude(pins_plan, 3.4, down: true)
  color pins "{BR}"
  // The shaft that carries the horn turns in here
  sketch neck_plan on xy(-6) {{ neck = circle(d: 9) }}
  neck = extrude(neck_plan, 2.4)
  sketch bore_plan on xy(-3.6) {{ bore = circle(d: 6.3) }}
  bore = cut(bore_plan, depth: 5)
{F("shaft", "[0, 0, 0]")}{F("screw_a", "[-8.3, 10.25, -1.5]")}{F("screw_b", "[-8.3, -10.25, -1.5]")}{F("socket_a", "[-26, 5.3, -33.5]", "[0, 0, -1]", "[0, 1, 0]")}{F("socket_b", "[-26, -5.3, -33.5]", "[0, 0, -1]", "[0, 1, 0]")}}}''')
w("servo_big_horn.part.txt", f'''
partdown 2
part "ST3215 horn" {{
  material "360 brass"
  color "{STEEL}"
  bought
  designation ""
  // From the maker's figures: 19.95 mm wide, 4.5 mm thick, four M3 holes on a 14 mm circle. It comes on the servo
  // rough: how high it stands is worked out from two published figures. Measure it first
  sketch horn_plan on xy {{ horn = circle(d: 19.95) }}
  horn = extrude(horn_plan, 4.5, down: true)
  rim = chamfer(edges(horn.top, horn.sides), 0.3)
  sketch shaft_plan on xy(-4.5) {{ shaft = circle(d: 5.9) }}
  shaft = extrude(shaft_plan, 3, down: true)
  sketch taps_plan on xy {{ taps = repeat(circle(d: 2.5), at: ring(center: [0, 0], d: 14, count: 4, start: 45 deg)) }}
  taps = cut(taps_plan, depth: 4.6)
  sketch middle_plan on xy {{ middle = circle(d: 2.5) }}
  middle = cut(middle_plan, depth: 6.5)
{F("face", "[0, 0, 0]")}}}''')
w("servo_small.part.txt", f'''
partdown 2
part "Bus servo SC09" {{
  material "PA12"
  color "{DARK}"
  mass 13.2 g
  bought
  designation "Waveshare SC09 (Feetech SCS0009), 6 V, 2.3 kg cm"
  // From the maker's figures: 23.2 x 12.1 x 25.25 mm, 3.95 mm splined shaft
  sketch case_plan on xy {{ case = rect(23.2, 12.1, center: [5.6, 0], corner: 0.8) }}
  case = extrude(case_plan, 19.5, down: true)
  sketch seam_plan on xy(-15.4) {{ seam = rect(40, 30, center: [5.6, 0]) - rect(22.7, 11.6, center: [5.6, 0], corner: 0.6) }}
  seam = cut(seam_plan, depth: 0.3)
  // rough: the maker gives no size for the two ears, nor the shaft's place along the case
  sketch ears_plan on xy(-6.8) {{ ears = rect(32.2, 12.1, center: [5.6, 0], corner: 0.8) - circle(d: 2, center: [19.5, 0]) - circle(d: 2, center: [-8.3, 0]) }}
  ears = extrude(ears_plan, 2.5)
  sketch neck_plan on xy {{ neck = circle(d: 9) }}
  neck = extrude(neck_plan, 2)
  sketch spline_plan on xy(2) {{ spline_end = circle(d: 3.95) }}
  spline_end = extrude(spline_plan, 3.75)
  color spline_end "{BR}"
  sketch tap_plan on spline_end.top {{ tap = circle(d: 1.7) }}
  tap = cut(tap_plan, depth: 5)
  // rough: its lead is fixed, and is taken to leave the bottom at the shaft's end
  sketch lead_plan on xy(-18.5) {{ lead = slot(from: [-3.2, -1.3], to: [-3.2, 1.3], width: 1.7) }}
  lead = cut(lead_plan, depth: 2)
{F("shaft", "[0, 0, 0]")}{F("tip", "[0, 0, 5.75]")}}}''')
w("servo_horn.part.txt", f'''
partdown 2
part "Small servo's horn" {{
  material "PA12"
  color "#e9e9e6"
  bought
  designation ""
  // rough: its size is a guess. It comes with the servo, and is glued into the gear or finger that it turns
  sketch plan on xy {{ horn = circle(d: 13) - circle(d: 3.95) }}
  horn = extrude(plan, 1.6)
  sketch holes_plan on horn.top {{ holes = repeat(circle(d: 1), at: ring(center: [0, 0], d: 10, count: 4)) }}
  holes = cut(holes_plan)
  sketch boss_plan on xy {{ boss = circle(d: 5) - circle(d: 3.95) }}
  boss = extrude(boss_plan, 2.75)
{F("seat", "[0, 0, 0]")}}}''')
w("servo_prop.part.txt", f'''
partdown 2
part "Servo prop" {{
  material "PETG"
  color "{BR}"
  made by print(walls: 3, infill: 25)
  // Stands on the base board under the shoulder servo, so that it can't drop. The servo's plugs and cables fit inside
  sketch plan on xy(-12) {{ wall = rect(45, 24.4, center: [-12.5, 0], corner: 1) - rect(41.4, 21.2, center: [-12.5, 0], corner: 1) }}
  wall = extrude(plan, 28.8)
  // The servo cable leaves here
  sketch gap_plan on xz {{ gap = rect(18, 20, center: [-6, 8]) }}
  gap = cut(gap_plan, depth: 40, both: true)
{F("foot", "[0, 0, 0]")}{F("print_bed", "[0, 0, -12]", "[0, 0, -1]")}}}''')
def bearing(n, t, i, o, m):
    w(n + ".part.txt", f'''
partdown 2
part "Bearing {t}" {{
  material "1018 steel"
  color "#aab0b8"
  mass {m} g
  bought
  designation "{t}, {i} x {o} x 7 mm"
  sketch half on xz {{ rings = path([{i/2}, 0.3], line([{i/2+.3}, 0]), line([{i/2+1.5}, 0]), line([{i/2+1.5}, 0.4]), line([{o/2-1.5}, 0.4]), line([{o/2-1.5}, 0]), line([{o/2-.3}, 0]), line([{o/2}, 0.3]), line([{o/2}, 6.7]), line([{o/2-.3}, 7]), line([{o/2-1.5}, 7]), line([{o/2-1.5}, 6.6]), line([{i/2+1.5}, 6.6]), line([{i/2+1.5}, 7]), line([{i/2+.3}, 7]), line([{i/2}, 6.7])) }}
  ring = revolve(half, axis: y)
  // The two rubber seals, which carry the letters RS in its name
  sketch seals_plan on xy(0.2) {{ seals = circle(d: {o-3}) - circle(d: {i+3}) }}
  seals = extrude(seals_plan, 0.3)
  sketch seals_b_plan on xy(6.5) {{ seals_b = circle(d: {o-3}) - circle(d: {i+3}) }}
  seals_b = extrude(seals_b_plan, 0.3)
  color seals "#7a4a35"
  color seals_b "#7a4a35"
{F("seat", "[0, 0, 0]")}}}''')
bearing("bearing", "6805-2RS", 25, 37, 22)
def spacer(n, t, i, o, h):
    w(n + ".part.txt", f'''
partdown 2
part "{t}" {{
  material "PETG"
  color "{BR}"
  made by print(walls: 4, infill: 100)
  or made by print(process: "SLS"), material "PA12"
  // Keeps the two bearings apart, which is what stops the arm from drooping
  sketch plan on xy {{ ring = circle(d: {o}) - circle(d: {i}) }}
  ring = extrude(plan, {h})
{F("seat", "[0, 0, 0]")}}}''')
spacer("spacer_shoulder", "Shoulder spacer", 32, 36.8, 17); spacer("spacer_elbow", "Elbow spacer", 32, 36.8, 7)
w("rail.part.txt", f'''
partdown 2
part "Lift rail" {{
  material "PETG"
  color "{BR}"
  made by print(walls: 4, infill: 100)
  // Takes the screws of a 100 mm MGN9 steel rail, so that a bought one fits in its place
  sketch plan on yz {{ section = polygon([[-3.2, 0], [3.2, 0], [3.2, 2.5], [4.7, 4], [4.7, 7], [-4.7, 7], [-4.7, 4], [-3.2, 2.5]]) }}
  bar = extrude(plan, 100)
  ends = chamfer(edges(bar.top, bar.sides), 0.6)
  screws = hole(bar.top, at: row(from: [10, 0], to: [90, 0], count: 5), d: 3.5, counterbore_d: 6, counterbore_depth: 3.5)
{F("seat", "[0, 0, 0]")}{FS("screw", [f"[{x}, 0, 3.5]" for x in (10, 30, 50, 70, 90)])}{F("print_bed", "[50, 0, 0]", "[0, 0, -1]")}}}''')
w("carriage.part.txt", f'''
partdown 2
part "Lift carriage" {{
  // The tightest gap that still slides freely, from the test print
  param gap: length = 0.15 in 0.05..0.3 "Gap on each side"
  material "PETG"
  color "{BR}"
  made by print(walls: 4, infill: 100)
  // Has the four screws and the height of an MGN9C steel carriage, so that a bought one fits in its place. It is 15 mm longer, to rock less
  // Its x runs up the rail, and z = 0 is the face that the head bolts to
  sketch plan on yz(-18.5) {{
    section = rect(20, 7.8, center: [0, -3.9], corner: 0.8) - polygon([[-3.2 - gap, -8], [3.2 + gap, -8], [3.2 + gap, -7.5 - 0.414*gap], [4.7 + gap, -6 - 0.414*gap], [4.7 + gap, -3 + gap], [-4.7 - gap, -3 + gap], [-4.7 - gap, -6 - 0.414*gap], [-3.2 - gap, -7.5 - 0.414*gap]])
  }}
  block = extrude(plan, 44)
  // Four M3 x 12 screws cut their own thread here
  sketch taps_plan on xy {{ taps = repeat(circle(d: 2.6), at: [[-5, -7.5], [-5, 7.5], [5, -7.5], [5, 7.5]]) }}
  taps = cut(taps_plan, depth: 7.8)
{F("seat", "[0, 0, 0]")}{F("print_bed", "[3.5, 0, 0]")}}}''')
def bolt(n, t, d, l, hd, hh, key):
    w(n + ".part.txt", f'''
partdown 2
part "{t}" {{
  material "304 stainless"
  color "{STEEL}"
  bought
  designation "ISO 4762 {t}"
  // The thread is drawn as a plain shank of its full diameter
  sketch head_plan on xy {{ head = circle(d: {hd}) }}
  head = extrude(head_plan, {hh})
  rim = chamfer(edges(head.top, head.sides), {hd*.05:.2f})
  sketch key_plan on head.top {{ key = ngon(6, across: {key}) }}
  key = cut(key_plan, depth: {hh*0.5:.1f})
  sketch shank_plan on xy {{ shank = circle(d: {d}) }}
  shank = extrude(shank_plan, {l}, down: true)
  tip = chamfer(edges(shank.bottom, shank.sides), {d*.12:.2f})
{F("seat", "[0, 0, 0]")}{F("tail", f"[0, 0, {-l}]")}}}''')
bolt("bolt_m5", "M5 x 35", 5, 35, 8.5, 5, 4); bolt("axle", "M4 x 16", 4, 16, 7, 4, 3); bolt("rail_screw", "M3 x 10", 3, 10, 5.5, 3, 2.5)
bolt("m3x12", "M3 x 12", 3, 12, 5.5, 3, 2.5); bolt("m3x8", "M3 x 8", 3, 8, 5.5, 3, 2.5); bolt("m4x20", "M4 x 20", 4, 20, 7, 4, 3)
def tapping(n, t, d, l, hd, hh, des):
    w(n + ".part.txt", f'''
partdown 2
part "{t}" {{
  material "304 stainless"
  color "{STEEL}"
  bought
  designation "{des}"
  // The thread is drawn as a plain shank of its full diameter
  sketch head_plan on xy {{ head = circle(d: {hd}) }}
  head = extrude(head_plan, {hh})
  round_top = fillet(edges(head.top, head.sides), {hh*.45:.2f})
  sketch key_plan on head.top {{ key = rect({hd*.55:.2f}, {hd*.14:.2f}) + rect({hd*.14:.2f}, {hd*.55:.2f}) }}
  key = cut(key_plan, depth: {hh*0.5:.1f})
  sketch shank_plan on xy {{ shank = circle(d: {d}) }}
  shank = extrude(shank_plan, {l}, down: true)
  tip = chamfer(edges(shank.bottom, shank.sides), {d*.25:.2f})
{F("seat", "[0, 0, 0]")}}}''')
tapping("m2x8", "M2 x 8 self-tapping", 2, 8, 3.8, 1.6, "M2 x 8 self-tapping screw, pan head")
tapping("m2x4", "M2 x 4", 2, 4, 3.5, 1.3, ""); tapping("horn_screw", "M3 x 6 horn screw", 3, 6, 5.5, 1.8, "")
w("nut_m5.part.txt", f'''
partdown 2
part "M5 nut" {{
  material "304 stainless"
  color "{STEEL}"
  bought
  designation "ISO 4032 M5 nut"
  sketch plan on xy {{ nut = ngon(6, across: 8) }}
  nut = extrude(plan, 4.7, down: true)
  sketch bore_plan on xy {{ bore = circle(d: 4.2) }}
  bore = cut(bore_plan)
{F("seat", "[0, 0, 0]")}}}''')
w("washer_m5.part.txt", f'''
partdown 2
part "M5 washer" {{
  material "304 stainless"
  color "{STEEL}"
  bought
  designation "ISO 7089 M5 washer, 10 mm wide"
  sketch plan on xy {{ washer = circle(d: 10) - circle(d: 5.3) }}
  washer = extrude(plan, 1, down: true)
{F("seat", "[0, 0, 0]")}}}''')
w("m3_flat.part.txt", f'''
partdown 2
part "M3 x 8 countersunk" {{
  material "304 stainless"
  color "{STEEL}"
  bought
  designation "ISO 10642 M3 x 8"
  // The thread is drawn as a plain shank of its full diameter
  sketch half on xz {{ half = path([0, 0], line([0, -8]), line([1.1, -8]), line([1.5, -7.6]), line([1.5, -1.25]), line([2.7, -0.05]), line([2.7, 0])) }}
  body = revolve(half, axis: y)
  sketch key_plan on xy {{ key = ngon(6, across: 2) }}
  key = cut(key_plan, depth: 1)
{F("seat", "[0, 0, 0]")}}}''')
# ---------------------------------------------------------------- cables. Every core is drawn, at its real thickness
def smooth(P, step=2.0):
    """points along a centripetal Catmull-Rom curve through P, with each one's place along it (0, 1, 2... at P)"""
    d = lambda a, b: sum((q-p)**2 for p, q in zip(a, b)) ** .5
    Q = [[2*a-b for a, b in zip(P[0], P[1])], *P, [2*a-b for a, b in zip(P[-1], P[-2])]]; out = []
    for i in range(1, len(Q)-2):
        p = Q[i-1:i+3]; t = [0.0]
        for j in range(3): t.append(t[-1] + max(d(p[j], p[j+1]), 1e-6) ** .5)
        n = max(2, round(d(p[1], p[2]) / step))
        for k in range(n):
            x = t[1] + (t[2]-t[1]) * k / n; L_ = lambda a, b, ta, tb: [(u*(tb-x) + v*(x-ta)) / (tb-ta) for u, v in zip(a, b)]
            A1, A2, A3 = (L_(p[j], p[j+1], t[j], t[j+1]) for j in range(3))
            out.append((i-1+k/n, L_(L_(A1, A2, t[0], t[2]), L_(A2, A3, t[1], t[3]), t[1], t[2])))
    return out + [(len(P)-1.0, list(P[-1]))]
def unit(v): n = sum(x*x for x in v) ** .5; return [x/n for x in v]
def cross(a, b): return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
def dot(a, b): return sum(x*y for x, y in zip(a, b))
def cores(way, d, ref, group=0, step=1.0, phase=0):
    """The three cores of a cable. way: (x, y, z, how) with how "t" (three in a triangle), "r" (half of a ring of six)
    or a vector, the way from each core to the next. ref: the direction of the first core where the ring begins"""
    from math import cos, sin, radians
    S = smooth([p[:3] for p in way], step); N = len(S)
    T = [unit([q-p for p, q in zip(S[max(i-1, 0)][1], S[min(i+1, N-1)][1])]) for i in range(N)]
    a0 = next((j for j, p in enumerate(way) if p[3] == "r"), 0); i0 = next(i for i, q in enumerate(S) if q[0] >= a0)
    U = [None] * N; flat = lambda u, t: unit([x - dot(u, t)*y for x, y in zip(u, t)])
    U[i0] = flat(ref, T[i0])
    for i in range(i0+1, N): U[i] = flat(U[i-1], T[i])
    for i in range(i0-1, -1, -1): U[i] = flat(U[i+1], T[i])
    res = [[], [], []]
    for (t, c_), u, tt in zip(S, U, T):
        v = cross(tt, u)
        def off(how, k):
            if how == "t": q, a_ = d*.62, 120*k - 60 + 180*group + phase
            elif how == "r": q, a_ = d*1.03, 60*k + 180*group
            else: return [(k-1)*x for x in how]
            return [q*(cos(radians(a_))*x + sin(radians(a_))*y) for x, y in zip(u, v)]
        j = min(int(t), len(way)-2); f = t - j; f = f*f*(3-2*f)
        for k in range(3): res[k].append([p + (1-f)*x + f*y for p, x, y in zip(c_, off(way[j][3], k), off(way[j+1][3], k))])
    return res
def settle(group):
    """Cables that lie together: moves their cores until none runs through another. group: {name: (way, d, ref, side)}"""
    import numpy as np
    out = {}
    for n, (way, d, ref, side) in group.items():
        def worst(ph):
            q = [np.array(x) for x in cores(way, d, ref, side, 1.0, ph)]
            return sum(np.clip(d - np.linalg.norm(q[a][:, None] - q[b][None], axis=2), 0, None).max(1).sum() for a, b in ((0, 1), (0, 2), (1, 2)))
        out[n] = [np.array(x) for x in cores(way, d, ref, side, 1.0, min(range(-180, 180, 20), key=worst))]
    X = [(n, k) for n in out for k in range(3)]; pts = [out[n][k] for n, k in X]; dd = [group[n][1] for n, _ in X]; org = [p.copy() for p in pts]
    for it in range(400):
        mv = [np.zeros_like(p) for p in pts]; bad = 0
        for a in range(len(X)):
            for b in range(a+1, len(X)):
                need = (dd[a] + dd[b]) / 2 + .06; D = pts[a][:, None] - pts[b][None]; q = np.linalg.norm(D, axis=2)
                for ax, i_, sg in ((1, a, 1), (0, b, -1)):
                    m = q.min(ax); w_ = np.where(m < need)[0]
                    if not len(w_): continue
                    o = q.argmin(ax)[w_]; dv = D[w_, o] if ax == 1 else D[o, w_]; bad = max(bad, (need - m[w_]).max())
                    mv[i_][w_] += sg * dv / np.maximum(m[w_], .05)[:, None] * (need - m[w_])[:, None] * .5
        for p, m, o in zip(pts, mv, org):
            m[:2] = 0; m[-2:] = 0; p += m
            e = p - o; e[2:-2] = .5*e[2:-2] + .25*(e[1:-3] + e[3:-1]); p[:] = o + e
        if bad < .03: break
    print("cores", list(group), "worst overlap left", round(float(bad) - .06, 2))
    def thin(p, k):  # fewer points where the core is nearly straight
        keep = [0]
        for i in range(1, len(p)-1):
            a_, b_ = p[i]-p[i-1], p[min(i+2, len(p)-1)]-p[i]
            far = np.linalg.norm(p[i]-p[keep[-1]]); bend = 1 - float(a_ @ b_ / (np.linalg.norm(a_)*np.linalg.norm(b_)+1e-9))
            if far > (1.9 if bend > .001 else 4 if bend > .0001 else 12): keep.append(i)
        return [[round(float(x), 2) for x in p[i]] for i in keep + [len(p)-1]]
    return {n: [thin(pts[X.index((n, k))], k) for k in range(3)] for n in out}
BIG3, SMALL3 = ("#c9201d", "#1d1f22", "#e9e6dc"), ("#e07b20", "#1d1f22", "#e9e6dc")
CABLES = []
def cable(n, t, way, d, cols, ref, group=0, seat="[0, 0, 0]", des="3-core servo cable, 0.5 mm2"):
    CABLES.append(n); WAYS[n] = (way, d, ref, group); INFO[n] = (t, cols, seat, des)
WAYS, INFO = {}, {}
def draw(*names):
    for n, q3 in settle({n: WAYS[n] for n in names}).items():
        t, cols, seat, des = INFO[n]; d = WAYS[n][1]
        lines = "".join(f"  core_{k} = tube(along: spline({json.dumps(q)}), d: {d})\n  color core_{k} \"{cols[k]}\"\n" for k, q in enumerate(q3))
        w(n + ".part.txt", f'''
partdown 2
part "{t}" {{
  material "PVC" (density: 2600 kg/m3)
  color "{DARK}"
  bought
  designation "{des}"
  // Real cable bends as the arm moves. Here it keeps one shape
{lines}{F("seat", seat)}}}''')
def wrap(n, t, pts, od, bore, des, seat="[0, 0, 0]"):
    q = json.dumps([[round(x, 3) for x in p] for _, p in smooth(pts, 6)])
    w(n + ".part.txt", f'''
partdown 2
part "{t}" {{
  material "PA12"
  color "{DARK}"
  bought
  designation "{des}"
  hose = tube(along: spline({q}), d: {od})
  bore = cut(along: spline({q}), d: {bore})
{F("seat", seat)}}}''')
D5, D2 = 1.8, 1.2   # thickness of one core: 0.5 mm2 cable, and the small servo's own lead
ARCH1 = [(0, -36, 10), (0, -50, 10.5), (0, -66, 26), (0, -71, 85), (0, -61, 138), (0, -30, 162), (0, -5, 150), (0, 0, 124)]
ARCH2 = [(0, 0, 177.5), (0, 0, 184), (4, 0, 194), (22, -1, 208), (50, -3, 211), (80, -5.5, 195), (L-97, -7, 162), (L-97, -7, 150), (L-97, -7, 138)]
R = lambda l, how="r": [(*p, how) for p in l]
row = lambda *v: tuple(2.5*x for x in v)
wrap("hose_shoulder", "Shoulder cable wrap", ARCH1, 7.7, 6, "8 mm spiral cable wrap")
wrap("hose_elbow", "Elbow cable wrap", ARCH2, 7.7, 6, "8 mm spiral cable wrap")
XR = [1, 0, 0]
cable("line_big_in", "Big line, from the console", [(-12.5, -2.6, -34, "t"), (-12.5, -2.6, -16, "t"), (-19, -4.4, -6, "t"), (-25.4, -5.3, 1, "t"), (-26, -5.3, 8, row(0, 1, 0)), (-26, -5.3, 13.4, row(0, 1, 0))], D5, BIG3, XR)
cable("line_big_1", "Big line, over the shoulder", [(-26, 5.3, 13.4, row(0, 1, 0)), (-26, 5.3, 8, row(0, 1, 0)), (-23.5, 5.3, 1, "t"), (-16, 5, -2.5, "t"), (-7, 2.5, 3, "t"), (-1.5, -7, 11, "t"), (0, -20, 10, "r"), *R(ARCH1)], D5, BIG3, XR, 0)
cable("line_small_1", "Small line, over the shoulder", [(-12.5, 2.6, -34, "t"), (-12.5, 2.6, -18, "t"), (-9, 0, -8.5, "t"), (-4, -4, -3, "t"), (-0.5, -7.5, 4, "t"), (0, -12, 8.4, "t"), (0, -20, 10, "r"), *R(ARCH1)], D5, SMALL3, XR, 1)
CH_ = [(0, 0, 122.8), (0.5, 0, 121.4), (2, 0, 120.3), (4.6, 0, 119.7), (10, 0, 119.7), (60, 0, 119.7), (110, 0, 119.7), (147, 0, 119.7), (153.4, 0, 120.9), (156.4, 0, 125), (156.9, 0, 131), (156.9, 0, 145), (156.9, 0, 160)]
cable("line_big_2", "Big line, in the upper arm", [*R(CH_), (156.6, 1.6, 168, "t"), (160, 4.6, 173, "t"), (166, 5.3, 173.4, row(0, 1, 0)), (169, 5.3, 170.4, row(0, 1, 0)), (169, 5.3, 166.6, row(0, 1, 0))], D5, BIG3, [0, 1, 0], 0)
cable("line_small_2", "Small line, in the upper arm", [*R(CH_), (157.6, -2.3, 167.5, "t"), (163, -5, 170.5, "t"), (175, -4.6, 172, "t"), (187, -1.4, 171, "t"), (194, 0, 173, "t"), (195, 0, 177.1, "t")], D5, SMALL3, [0, 1, 0], 1)
SPX = A - 12.5   # the three splices lie in the room behind the lift servo
cable("line_small_3", "Small line, over the elbow", [*R(ARCH2, "t"), (L-97, -7, 131, "t"), (L-95.4, -8.2, 126.4, "t"), (SPX-5.5, -11.6, 125, (0, 0, 2.4)), (SPX-1.4, -13.1, 125, (0, 0, 3.25)), (SPX+1.2, -13.2, 125, (0, 0, 3.25))], D5, SMALL3, XR)
LEAD = dict(cols=SMALL3, des="the servo's own lead")
cable("lead_lift", "Lift servo's lead", [(SPX+9, -12.55, 125, (0, 0, 3.25)), (SPX+11, -12.4, 125, (0, 0, 3.2)), (SPX+14, -12.4, 125, (0, 0, 1.8)), (A+2.9, -12.1, 125, (0, 0, 1.4)), (A+3.2, -10.3, 125, (0, 0, 1.3))], D2, ref=[0, 0, 1], **LEAD)
cable("lead_grip_1", "Grip servo's lead, in the forearm", [(SPX+9, -13.85, 125, (0, 0, 3.25)), (SPX+10.8, -14.1, 125.2, (0, 0, 3.15)), (SPX+12, -14.4, 127.6, (0, 0, 1.4)), (A, -13.2, 131, "t"), (A, -13.2, 135.4, "t"), (A, -14.4, 137.5, "t"), (A, -17, 138, "t"), (A, -20, 137.8, "t"), (A, -22.1, 135.4, "t"), (A, -22.3, 131, "t"), (A, -22.3, 106, "t")], D2, ref=[0, 1, 0], **LEAD)
LX = A + 12   # the loop of loose lead between the forearm and the head
arc_ = [(LX - 12*cos_, -22.3, 78 - 12*sin_) for cos_, sin_ in ((1, 0), (.9239, .3827), (.7071, .7071), (.3827, .9239), (0, 1), (-.3827, .9239), (-.7071, .7071), (-.9239, .3827), (-1, 0))]
wrap("lead_loop", "Loop of the grip lead", [(A, -22.3, 105.3), (A, -22.3, 90), *arc_, (A+24, -22.3, 90), (A+24, -22.3, 107.5)], 4.8, 3.6, "5 mm spiral cable wrap", f"[{L}, 0, 0]")
cable("lead_grip_2", "Grip servo's lead, in the loop", R(arc_, "t"), D2, ref=[0, 1, 0], seat=f"[{L}, 0, 0]", **LEAD)
cable("lead_grip_3", "Grip servo's lead, in the head", [(-26, -9, 62.8, (0, 1.3, 0)), (-28.2, -9, 63.6, (0, 1.3, 0)), (-29.2, -9.2, 68, "t"), (-29, -9.2, 78, "t"), (-28.5, -8.6, 86, "t"), (-28.5, -8.5, 100, "t"), (-30, -10.5, 107, "t"), (-35, -16, 112.5, "t"), (-40.6, -21, 112.8, "t"), (-43, -22.3, 108.5, "t"), (-43, -22.3, 100, "t"), (-43, -22.3, 79, "t")], D2, ref=[0, 1, 0], seat="[6, 0, 0]", **LEAD)
draw("line_big_in", "line_big_1", "line_small_1"); draw("line_big_2", "line_small_2"); draw("line_small_3", "lead_lift", "lead_grip_1"); draw("lead_grip_2"); draw("lead_grip_3")
w("plug_3pin.part.txt", f'''
partdown 2
part "3-pin servo plug" {{
  material "PA12"
  color "#efe9da"
  bought
  designation "Molex 5264 plug, 3-pin, 2.5 mm pitch"
  // 9.9 x 3.9 mm is from the maker. rough: how far it stands out of the servo is a guess
  sketch plan on xy(-3.8) {{ plug = rect(9.9, 3.9, corner: 0.3) }}
  plug = extrude(plan, 9.8)
  sketch pins_plan on plug.bottom {{ pins = repeat(rect(1.3, 1.3), at: [[-2.5, 0], [0, 0], [2.5, 0]]) }}
  pins = cut(pins_plan, depth: 5)
  sketch ways_plan on plug.top {{ ways = repeat(circle(d: 2), at: [[-2.5, 0], [0, 0], [2.5, 0]]) }}
  ways = cut(ways_plan, depth: 2)
{F("seat", "[0, 0, 0]")}}}''')
w("splice.part.txt", f'''
partdown 2
part "Heat-shrink on a solder joint" {{
  material "PVC" (density: 1400 kg/m3)
  color "{DARK}"
  bought
  designation "3 mm heat-shrink tube, 10 mm long"
  // The soldered joint is inside
  sketch plan on xy {{ sleeve = circle(d: 3.15) }}
  sleeve = extrude(plan, 10)
  sketch in_plan on xy(2.2) {{ way_in = circle(d: 2.2) }}
  way_in = cut(in_plan, depth: 2.2)
  sketch out_plan on sleeve.top {{ way_out = slot(from: [0, -0.65], to: [0, 0.65], width: 1.6) }}
  way_out = cut(out_plan, depth: 2.2)
  rim = chamfer(edges(sleeve.top, sleeve.sides), 0.3)
{F("seat", "[0, 0, 0]")}}}''')

# ---------------------------------------------------------------- arm assembly
def arm(col, sfx):
    m = f'''partdown 2
assembly "{col} arm" {{
  param shoulder_at: angle = 0 in -200..200 "Shoulder"
  param elbow_at: angle = 60 in 0..152 "Elbow"
  param lift_at: length = 55 in 0..55 "Lift"
  param grip_at: angle = 0 in 0..24 "Grip"
'''
    for n in ("column","upper","forearm","head","elbow_cap","gear_cover","face_plate","gripper_cover","rack_guard"): m += f'  use {n} = part("{n}{sfx}.part")\n'
    for n in ("hub","inlay","plug","servo_plate","joint_cover","finger_a","finger_b","pinion","servo_prop","spacer_shoulder","spacer_elbow","rail","carriage","axle","hose_shoulder","hose_elbow",*CABLES,"lead_loop"): m += f'  use {n} = part("{n}.part")\n'
    for n, f in (("servo_shoulder","servo_big"),("servo_elbow","servo_big"),("horn_shoulder","servo_big_horn"),("horn_elbow","servo_big_horn"),("servo_lift","servo_small"),("servo_grip","servo_small"),("horn_lift","servo_horn"),("horn_grip","servo_horn")): m += f'  use {n} = part("{f}.part")\n'
    m += """  use bearings_shoulder = part("bearing.part", copies: 2)
  use bearings_elbow = part("bearing.part", copies: 2)
  use bolts = part("bolt_m5.part", copies: 4)
  use rail_screws = part("rail_screw.part", copies: 5)
  use flat_screws = part("m3_flat.part", copies: 11)
  use servo_screws = part("m2x8.part", copies: 4)
  use horn_screws = part("m3x12.part", copies: 8)
  use middle_screws = part("horn_screw.part", copies: 2)
  use arm_screws = part("m4x20.part", copies: 4)
  use cap_screws = part("m3x8.part", copies: 4)
  use carriage_screws = part("m3x12.part", copies: 4)
  use small_screws = part("m2x4.part", copies: 2)
  use plugs = part("plug_3pin.part", copies: 3)
  use splices = part("splice.part", copies: 3)

  // The four motions, one servo each
  joint shoulder = revolute(column.shoulder, upper.shoulder, same_way: true, limit: -52..115 deg, at: shoulder_at)
  joint elbow = revolute(upper.elbow, forearm.elbow, same_way: true, limit: 0..150 deg, at: elbow_at)
  joint lift = prismatic(forearm.lift, head.slide, same_way: true, limit: 0..55, at: lift_at)
  joint grip = revolute(head.finger_a, finger_a.axis, same_way: true, limit: 0..24 deg, at: grip_at)
  joint grip_b = revolute(head.finger_b, finger_b.axis, same_way: true, follows: grip, ratio: 1, at: grip_at)
  // The loop of loose lead rolls at half the head's speed
  joint loop = prismatic(forearm.lift, lead_loop.seat, same_way: true, follows: lift, ratio: 0.5, at: lift_at / 2)
  // The pinion climbs the rack: 24 teeth of module 1
  joint pinion_turn = revolute(forearm.pinion, pinion.axis, same_way: true, follows: lift, per_turn: -75.398, at: -lift_at / 75.398 * 360 deg)

"""
    fixed = [("upper.hub","hub.top"),("upper.inlay","inlay.seat"),("upper.cap","elbow_cap.seat"),("forearm.plug","plug.seat"),("forearm.lift_servo","servo_plate.seat"),("forearm.lift_servo","gear_cover.seat"),("forearm.cover","joint_cover.seat"),("head.face","face_plate.seat"),("face_plate.cover","gripper_cover.seat"),("head.rack_side","rack_guard.seat"),("head.axle","axle.seat"),
      ("column.shoulder","servo_prop.foot"),("column.servo","servo_shoulder.shaft"),("upper.servo","servo_elbow.shaft"),("forearm.lift_servo","servo_lift.shaft"),("head.servo","servo_grip.shaft"),
      ("column.bearing_a","bearings_shoulder[0].seat"),("column.bearing_b","bearings_shoulder[1].seat"),("upper.bearing_a","bearings_elbow[0].seat"),("upper.bearing_b","bearings_elbow[1].seat"),
      ("forearm.rail","rail.seat"),("head.carriage","carriage.seat"),("column.shoulder","hose_shoulder.seat"),("forearm.elbow","hose_elbow.seat")]
    fixed += [(f"column.bolt_{i}", f"bolts[{i}].seat") for i in range(4)] + [(f"rail.screw_{i}", f"rail_screws[{i}].seat") for i in range(5)]
    fixed += [("column.shoulder", f"{n}.seat") for n in ("line_big_in", "line_big_1", "line_small_1")] + [("upper.shoulder", f"{n}.seat") for n in ("line_big_2", "line_small_2")]
    fixed += [("forearm.elbow", f"{n}.seat") for n in ("line_small_3", "lead_lift", "lead_grip_1")] + [("lead_loop.seat", "lead_grip_2.seat"), ("head.slide", "lead_grip_3.seat")]
    fixed += [(f"{p}.m2_{i}", f"servo_screws[{2*k+i}].seat") for k, p in enumerate(("column", "upper")) for i in (0, 1)]
    fixed += [(f"{p}.horn_screw_{i}", f"horn_screws[{4*k+i}].seat") for k, p in enumerate(("hub", "forearm")) for i in range(4)]
    fixed += [("hub.horn", "horn_shoulder.face"), ("forearm.horn", "horn_elbow.face"), ("horn_shoulder.face", "middle_screws[0].seat"), ("horn_elbow.face", "middle_screws[1].seat"), ("servo_lift.tip", "small_screws[0].seat"), ("servo_grip.tip", "small_screws[1].seat")]
    fixed += [(f"upper.arm_screw_{i}", f"arm_screws[{i}].seat") for i in range(4)] + [(f"elbow_cap.screw_{i}", f"cap_screws[{i}].seat") for i in range(4)] + [(f"head.carriage_screw_{i}", f"carriage_screws[{i}].seat") for i in range(4)]
    fixed += [("servo_shoulder.socket_a", "plugs[0].seat"), ("servo_shoulder.socket_b", "plugs[1].seat"), ("servo_elbow.socket_b", "plugs[2].seat")] + [(f"forearm.splice_{i}", f"splices[{i}].seat") for i in range(3)]
    fs = [f"gripper_cover.screw_{i}" for i in (0, 1)] + [f"face_plate.screw_{i}" for i in (2, 3)] + [f"servo_plate.screw_{i}" for i in (0, 1)] + [f"gear_cover.screw_{i}" for i in (0, 1)] + [f"rack_guard.screw_{i}" for i in (0, 1)] + ["joint_cover.screw"]
    fixed += [(s, f"flat_screws[{i}].seat") for i, s in enumerate(fs)]
    m += "".join(f"  joint fix_{i} = fixed({a}, {b}, same_way: true)\n" for i, (a, b) in enumerate(fixed))
    m += "  joint horn_1 = fixed(finger_a.axis, horn_grip.seat, same_way: true, offset_a: place(origin: [0, 0, 4], z: [0, 0, -1]))\n  joint horn_2 = fixed(pinion.axis, horn_lift.seat, same_way: true, offset_a: place(origin: [0, 0, -3.2], z: [0, 0, 1]))\n"
    m += "  joint spacer_1 = fixed(column.bearing_a, spacer_shoulder.seat, same_way: true, offset_a: place(origin: [0, 0, 7], z: [0, 0, 1]))\n  joint spacer_2 = fixed(upper.bearing_b, spacer_elbow.seat, same_way: true, offset_a: place(origin: [0, 0, 7], z: [0, 0, 1]))\n"
    m += "".join(f"  fit thread_{i} = threaded({a}, {b})\n" for i, (a, b) in enumerate([("servo_screws[0]", "servo_shoulder"), ("servo_screws[1]", "servo_shoulder"), ("servo_screws[2]", "servo_elbow"), ("servo_screws[3]", "servo_elbow"), *[(f"horn_screws[{i}]", "horn_shoulder" if i < 4 else "horn_elbow") for i in range(8)], ("middle_screws[0]", "horn_shoulder"), ("middle_screws[1]", "horn_elbow"), ("small_screws[0]", "servo_lift"), ("small_screws[1]", "servo_grip"), ("arm_screws", "hub"), ("cap_screws", "upper"), ("carriage_screws", "carriage"), ("rail_screws", "forearm"), ("axle", "head"), *[(f"flat_screws[{i}]", "forearm" if i in (4, 5, 6, 7, 10) else "head") for i in range(11)]]))
    w(f"arm_{col.lower()}.asm.txt", m + "}")
arm("Ivory", ""); arm("Red", "_red")

# ---------------------------------------------------------------- table, board, trays, control box
SQ = 35; c = [-122.5 + SQ*i for i in range(8)]
pts = lambda l: "[" + ", ".join(f"[{a:g}, {b:g}]" for a, b in l) + "]"
ab = [(round(x*52*0.70711,2), round(y*52*0.70711 + s*YB,2)) for s in (-1,1) for x in (-1,1) for y in (-1,1)]
w("table.part.txt", f'''
partdown 2
part "Base board" {{
  param thick: length = 18 in 12..25 "Thickness"
  material "Birch plywood" (density: 680 kg/m3)
  color "#2f5a52"
  made by saw then drill then coat
  or made by cnc_router
  // One rigid board carries both arms, so nothing can move out of line
  sketch plan on xy(-12) {{ outline = rect(470, 600, corner: 28) }}
  board = extrude(plan, thick, down: true)
  edge = fillet(edges(board.top, board.sides), 3)
  bolts = hole(board.top, at: {pts(ab)}, d: 5.4)
  // The cables run under the board and come up inside each column
  cable_holes = hole(board.top, at: [[-12.5, -{YB}], [12.5, {YB}]], d: 16)
{F("top", "[0, 0, 0]")}{FS("foot", [f"[{x}, {y}, -30]" for x, y in ((-200, -265), (200, -265), (-200, 265), (200, 265), (0, 0))], "[0, 0, -1]")}}}''')
# Four quarters, drawn as their own player sees them: the near half, left and right
MD, MT = 6, 2    # every magnet: across, thick
w("magnet.part.txt", f'''
partdown 2
part "Magnet, 6 x 2 mm" {{
  material "Neodymium N42" (density: 7500 kg/m3)
  color "#c9ccd2"
  bought
  designation "Neodymium disc magnet, N42, 6 x 2 mm"
  sketch plan on xy {{ disc = circle(d: {MD}) }}
  disc = extrude(plan, {MT}, down: true)
{F("top", "[0, 0, 0]")}}}''')
def light(x, y): return (round((x+122.5)/SQ) + round((y+122.5)/SQ)) % 2 == 1
for who, files, ranks in (("ivory", "abcdefgh", "1234"), ("red", "hgfedcba", "8765")):
    for nm, sx in (("left", -1), ("right", 1)):
        sq4 = [(x, y) for x in c for y in c[:4] if x*sx > 0]; lt = [p for p in sq4 if light(*p)]
        marks = [f'text("{files[i]}", height: 5.5, at: [{x:g}, -148.4], align: center)' for i, x in enumerate(c) if x*sx > 0] + [f'text("{ranks[j]}", height: 5.5, at: [{sx*146:g}, {y-2.75:g}], align: center)' for j, y in enumerate(c[:4])]
        scr = [p for p in lt if (abs(p[0]), abs(p[1])) in ((17.5, 52.5), (122.5, 87.5), (52.5, 17.5), (87.5, 122.5), (17.5, 17.5), (122.5, 122.5))]
        scr = [min(lt, key=lambda p: abs(p[0])+abs(p[1])), max(lt, key=lambda p: abs(p[0])+abs(p[1]))]
        scr = [(x + (10 if x < 0 else -10), y + 10) for x, y in scr]   # beside the square's magnet
        w(f"board_{who}_{nm}.part.txt", f'''
partdown 2
part "Board quarter, {who} {nm}" {{
  material "PETG"
  color "#4a2f24"
  made by print(walls: 3, infill: 15)
  // A quarter of the board, so that it fits a 180 mm printer. Its inner corner is the middle of the board
  sketch plan on xy {{ outline = rect(152, 152, center: [{sx*76}, -76]) }}
  body = extrude(plan, 12, down: true)
  edge = chamfer(edges(body.top, body.{nm}), 2)
  edge_front = chamfer(edges(body.top, body.front), 2)
  // Light squares drop into these pockets, over two wood screws into the base board
  sketch pockets_plan on xy {{ pockets = repeat(rect(34.95, 34.95), at: {pts(lt)}) }}
  pockets = cut(pockets_plan, depth: 2)
  sketch screws_plan on xy(-2) {{ screws = repeat(circle(d: 4), at: {pts(scr)}) }}
  screws = cut(screws_plan, depth: 10)
  sketch heads_plan on xy(-2) {{ heads = repeat(circle(d: 8), at: {pts(scr)}) }}
  heads = cut(heads_plan, depth: 2, draft: 40 deg)
  // A magnet goes up into each square from below, 2.4 mm under the playing surface. The base board then closes the holes
  sketch magnets_plan on xy(-2.4) {{ magnets = repeat(circle(d: {MD+.2:g}), at: {pts(sq4)}) }}
  magnets = cut(magnets_plan, depth: 10)
  // Raised by two layers: change filament there for the light color
  sketch marks_plan on xy {{ marks = {" + ".join(marks)} }}
  marks = extrude(marks_plan, 0.4)
  color marks "#ead7ae"
{F("middle", "[0, 0, 0]")}{FS("magnet", [f"[{x:g}, {y:g}, -2.4]" for x, y in sq4])}{F("print_bed", f"[{sx*76}, -76, -12]", "[0, 0, -1]")}}}''')
w("tile.part.txt", f'''
partdown 2
part "Light square" {{
  material "PETG"
  color "#ead7ae"
  made by print(walls: 3, infill: 30)
  sketch plan on xy {{ tile = rect(34.7, 34.7) }}
  tile = extrude(plan, 2, down: true)
{F("top", "[0, 0, 0]")}{F("print_bed", "[0, 0, 0]")}}}''')
slots = [(x, y) for x in (-17.5, 17.5) for y in (-52.5, -17.5, 17.5, 52.5)]
w("tray.part.txt", f'''
partdown 2
part "Capture tray" {{
  material "PETG"
  color "#2f5a52"
  made by print(walls: 3, infill: 15)
  or made by laser, material "Birch plywood" (density: 680 kg/m3)
  // Its top is level with the board, so the arm uses one height everywhere
  sketch plan on xy {{ outline = rect(72, 137, corner: 8) }}
  body = extrude(plan, 12, down: true)
  edge = fillet(edges(body.top, body.sides), 2)
  sketch rings_plan on xy {{ rings = repeat(circle(d: 28) - circle(d: 26), at: {pts(slots)}) }}
  rings = extrude(rings_plan, 0.4)
  color rings "{BR}"
  // The same magnets as the board's, put in from below
  sketch magnets_plan on xy(-2.4) {{ magnets = repeat(circle(d: {MD+.2:g}), at: {pts(slots)}) }}
  magnets = cut(magnets_plan, depth: 10)
{F("top", "[0, 0, 0]")}{FS("magnet", [f"[{x:g}, {y:g}, -2.4]" for x, y in slots])}}}''')
# The buttons' keys, in the order of the lid, from the back to the front
BTN = [("setup", "SET UP", "#2f6fd0", "blue"), ("start", "START", "#2fa34a", "green"), ("pause", "PAUSE", "#e3b81f", "yellow"), ("reset", "RESET", "#f4f4f0", "white"), ("release", "RELEASE", "#d0302a", "red")]
BX, BY, SWY = -299, [52 - 22*i for i in range(5)], -73
LID = [(x, y) for x in (-310.5, -243.5) for y in (-96.5, 96.5)]
w("console.part.txt", f'''
partdown 2
part "Console" {{
  material "PETG"
  color "#2f5a52"
  made by print(walls: 3, infill: 20)
  // Docks on the base board's left edge and holds all the electronics
  sketch plan on xy(-40) {{ outline = rect(84, 210, center: [-277, 0], corner: 14) + rect(30, 210, center: [-250.1, 0], corner: 3) }}
  body = extrude(plan, 54.8)
  edge = chamfer(edges(body.bottom, body.sides), 1.5)
  sketch room_plan on body.top {{ room = rect(78, 204, center: [-277, 0], corner: 6) }}
  room = cut(room_plan, depth: 51.8)
  // The ears that carry the lid's four M3 x 8 screws
  sketch ears_plan on xy(14.8) {{ ears = repeat(circle(d: 12), at: {pts(LID)}) }}
  ears = extrude(ears_plan, 51.8, down: true)
  lid_holes = hole(body.top, at: {pts(LID)}, d: 2.6, depth: 10)
  // A tongue under the base board takes three wood screws from below
  sketch tongue_plan on xy(-40) {{ tongue = rect(34, 130, center: [-220, 0], corner: 4) }}
  tongue = extrude(tongue_plan, 9.9)
  screws = hole(tongue.bottom, at: [[-214, -50], [-214, 0], [-214, 50]], d: 4.2, counterbore_d: 8.5, counterbore_depth: 5)
  // The arms' cables leave here, under the base board
  sketch ways_plan on xy(-30.1) {{ ways = repeat(rect(40, 14, center: [-222, 0]), at: [[0, -26], [0, 26]]) }}
  ways = cut(ways_plan, depth: 6)
  // Back panel: the 12 V socket and three USB leads to the computer
  sketch panel_plan on xz(-100) {{ panel = circle(d: 8.2, center: [-300, -8]) + slot(from: [-267, -8], to: [-251, -8], width: 9) }}
  panel = cut(panel_plan, depth: 8)
  sketch vents_plan on yz(-314) {{ vents = repeat(slot(from: [0, -22], to: [0, -4], width: 3), at: row(from: [-56, 0], to: [56, 0], count: 15)) }}
  vents = cut(vents_plan, depth: 6)
{F("lid", "[0, 0, 14.8]")}{F("base", "[0, 0, 0]")}{F("adapter_0", "[-266, -30, -37]")}{F("adapter_1", "[-266, 9, -37]")}{F("buck", "[-266, 45, -37]")}{F("pico", "[-303, 64, -37]", "[0, 0, 1]", "[-1, 0, 0]")}{F("fuse", "[-277, -93, -37]")}{F("minus", "[-262, -74.5, -37]", "[0, 0, 1]", "[-1, 0, 0]")}{F("switched", "[-294, -74.5, -37]", "[0, 0, 1]", "[-1, 0, 0]")}{F("socket", "[-300, 105, -8]", "[0, 1, 0]")}{F("print_bed", "[-277, 0, -40]", "[0, 0, -1]")}}}''')
w("console_lid.part.txt", f'''
partdown 2
part "Console lid" {{
  material "PETG"
  color "{IV}"
  made by print(walls: 4, infill: 30)
  sketch plan on xy {{ outline = rect(84, 210, center: [-277, 0], corner: 14) + rect(30, 210, center: [-250.1, 0], corner: 3) }}
  body = extrude(plan, 4)
  edge = chamfer(edges(body.top, body.sides), 1.5)
  // One power switch and five buttons, each with its own light
  sketch hole_plan on body.top {{ holes = circle(d: 20.2, center: [{BX}, {SWY}]) + repeat(circle(d: 16.2), at: {pts([(BX, y) for y in BY])}) }}
  holes = cut(hole_plan)
  sketch words_plan on body.top {{ words = {" + ".join(f'text("{t}", height: 5.5, at: [{BX+15}, {y-2.75:g}])' for (_, t, *_), y in zip(BTN, BY))} + text("POWER", height: 7, at: [{BX+17}, {SWY-3.5:g}]) }}
  words = extrude(words_plan, 0.4)
  color words "#2f5a52"
  // A line sets the power switch apart: it is the one that always stops the arms
  sketch line_plan on body.top {{ line = rect(66, 1.2, center: [-277, -51.5]) }}
  line = extrude(line_plan, 0.4)
  color line "#a5302b"
  screws = hole(body.top, at: {pts(LID)}, d: 3.3, countersink_d: 6)
{F("seat", "[0, 0, 0]")}{F("switch", f"[{BX}, {SWY}, 4]")}{FS("button", [f"[{BX}, {y}, 4]" for y in BY])}{FS("screw", [f"[{x}, {y}, 4]" for x, y in LID])}{F("print_bed", "[-277, 0, 0]", "[0, 0, -1]")}}}''')
def box(n, t, x, y, z, col, des, mat="ABS"):
    w(n + ".part.txt", f'''
partdown 2
part "{t}" {{
  material "{mat}"
  color "{col}"
  bought
  designation "{des}"
  // rough: outline only
  sketch plan on xy {{ outline = rect({x}, {y}, corner: 1) }}
  body = extrude(plan, {z})
{F("seat", "[0, 0, 0]")}}}''')
def device(n, t, des, col, feats, mat="ABS"):
    """A bought part with its terminals roughly drawn, so that wires can end on them"""
    w(n + ".part.txt", f'''
partdown 2
part "{t}" {{
  material "{mat}"
  color "{col}"
  bought
  designation "{des}"
  // rough: the outline is right, but terminals may sit elsewhere on the real one
{feats}
{F("seat", "[0, 0, 0]")}}}''')
device("adapter", "Servo adapter", "Waveshare Bus Servo Adapter (A), 42 x 33 mm", "#1f3f7a", """  sketch plan on xy { outline = rect(42, 33, corner: 1) }
  body = extrude(plan, 4)
  sketch power_plan on body.top { power = rect(8, 11, center: [-16.5, 9]) }
  power = extrude(power_plan, 10)
  color power "#2f8a4a"
  sketch usb_plan on body.top { usb = rect(8, 9, center: [-17, -8]) }
  usb = extrude(usb_plan, 3.4)
  color usb "#b9bdc4"
  sketch ports_plan on body.top { ports = rect(6, 8.5, center: [17.5, 8]) + rect(6, 8.5, center: [17.5, -8]) }
  ports = extrude(ports_plan, 8)
  color ports "#efe7d3\"""")
device("buck", "6 V converter", "12 V to 6 V step-down converter, 5 A", "#7a2f1f", """  sketch plan on xy { outline = rect(45, 22, corner: 1) }
  body = extrude(plan, 6)
  sketch ends_plan on body.top { ends = rect(8, 12, center: [-18, 0]) + rect(8, 12, center: [18, 0]) }
  ends = extrude(ends_plan, 8)
  color ends "#2f8a4a\"""")
device("pico", "Button board", "Raspberry Pi Pico H, 51 x 21 mm, taped in with its pins up", "#2f8a4a", """  sketch plan on xy(2.7) { outline = rect(21, 51, corner: 1) }
  body = extrude(plan, 1)
  sketch usb_plan on xy { usb = rect(7.5, 5.6, center: [0, 24]) }
  usb = extrude(usb_plan, 2.7)
  color usb "#b9bdc4"
  sketch strips_plan on body.top { strips = repeat(rect(2.5, 50.8), at: [[-8.89, 0], [8.89, 0]]) }
  strips = extrude(strips_plan, 2.5)
  color strips "#1d1f22"
  sketch pins_plan on strips.top { pins = repeat(rect(0.64, 0.64), at: row(from: [-8.89, -24.13], to: [-8.89, 24.13], count: 20)) + repeat(rect(0.64, 0.64), at: row(from: [8.89, -24.13], to: [8.89, 24.13], count: 20)) }
  pins = extrude(pins_plan, 6)
  color pins "#c9a94a\"""")
device("fuse", "Fuse holder", "Inline blade fuse holder with a 7.5 A fuse, 36 x 14 x 14 mm or smaller", DARK, """  sketch plan on xy { outline = rect(36, 14, corner: 2) }
  body = extrude(plan, 11)
  sketch blade_plan on body.top { blade = rect(19, 5) }
  blade = extrude(blade_plan, 3)
  color blade "#8a5a2b\"""")
device("socket", "Power socket", "Panel socket, 5.5 x 2.1 mm, for an 8 mm hole", DARK, """  sketch plan on xy { barrel = circle(d: 7.8) }
  barrel = extrude(plan, 18, down: true)
  sketch rim_plan on xy { rim = circle(d: 11) - circle(d: 5.5) }
  rim = extrude(rim_plan, 2)""")
for n, k_, ln in (("lever_5", 5, 30),):
    device(n, f"{k_}-way lever connector", f"Lever wire connector, {k_}-way, 0.2 to 4 mm2, such as Wago 221-{410+k_}", "#c9cdd2", f"""  sketch plan on xy {{ outline = rect({ln}, 18.6, corner: 1) }}
  body = extrude(plan, 8.4)
  sketch levers_plan on body.top {{ levers = repeat(rect(4.4, 9), at: row(from: [{-(k_-1)*2.8:g}, 3], to: [{(k_-1)*2.8:g}, 3], count: {k_})) }}
  levers = extrude(levers_plan, 0.8)
  color levers "#e07b20\"""")
w("foot.part.txt", f'''
partdown 2
part "Rubber foot" {{
  material "Rubber" (density: 1100 kg/m3)
  color "{DARK}"
  bought
  designation "Screw-on rubber foot, 25 mm wide, 12 mm high"
  sketch half on xz {{ half = path([0, 0], line([12.5, 0]), line([11, 12]), line([0, 12])) }}
  body = revolve(half, axis: y)
{F("seat", "[0, 0, 0]")}}}''')
w("switch.part.txt", f'''
partdown 2
part "Power switch" {{
  material "ABS"
  color "{DARK}"
  bought
  designation "Round rocker switch with LED, 12 V DC, 16 A or more, for a 20.2 mm hole"
  // rough: the hole is right, but the depth and the order of the blades may differ on the real one
  sketch half on xz {{ half = path([0, -17], line([9.9, -17]), line([9.9, 0]), line([11.5, 0]), line([11.5, 1.2]), line([10.7, 2]), line([0, 2])) }}
  body = revolve(half, axis: y)
  sketch rocker_plan on yz(-5) {{ rocker = polygon([[-7.8, 2], [7.8, 2], [7.8, 6.4], [0, 3.6], [-7.8, 2.8]]) }}
  rocker = extrude(rocker_plan, 10)
  color rocker "#7fd08a"
  sketch blades_plan on xy(-17) {{ blades = repeat(rect(0.8, 4.8), at: [[-6, 0], [0, 0], [6, 0]]) }}
  blades = extrude(blades_plan, 8, down: true)
  color blades "#b9bdc4"
{F("seat", "[0, 0, 0]")}}}''')
for key, label, colr, name in BTN:
    w(f"button_{key}.part.txt", f'''
partdown 2
part "{label} button" {{
  material "ABS"
  color "{colr}"
  bought
  designation "Lit push button, 16 mm, momentary, {name}, such as Adafruit {dict(blue=1477, green=1440, yellow=1441, white=1479, red=1439)[name]}"
  // rough: the outline is right, but the pins may sit elsewhere on the real one
  sketch half on xz {{ half = path([0, 0], line([9, 0]), line([9, 1.6]), line([7.2, 1.6]), line([7.2, 4.4]), line([6.6, 5]), line([0, 5])) }}
  cap = revolve(half, axis: y)
  sketch shaft_plan on xy {{ shaft = circle(d: 15.5) }}
  shaft = extrude(shaft_plan, 18.7, down: true)
  color shaft "{DARK}"
  sketch pins_plan on xy(-18.7) {{ pins = repeat(rect(1.6, 0.6), at: [[-4, 0], [4, 0], [0, 4], [0, -4]]) }}
  pins = extrude(pins_plan, 5.7, down: true)
  color pins "#b9bdc4"
{F("seat", "[0, 0, 0]")}}}''')

# ---------------------------------------------------------------- pieces: equal height, equal knob
stem = lambda z: f"spline([[4.2, {z+1}], [2.6, {z+3.5}]]), line([2.5, 36])" 
FOOT = "[0, 0], line([11, 0]), line([11, 2.5]), arc([9.5, 4], center: [9.5, 2.5], way: ccw), line([9, 4.6])"
prof = {
 "pawn":   FOOT + ", spline([[5.4, 8], [4, 13]]), line([6.4, 14.4]), line([4, 15.6]), arc([2.5, 24.5], through: [5.9, 20.6]), line([2.5, 36])",
 "rook":   FOOT + ", spline([[7, 8], [6, 14], [6.3, 18]]), line([8.6, 20]), line([8.6, 28]), line([2.5, 28]), line([2.5, 36])",
 "knight": FOOT + ", line([8, 7]), line([2.5, 7]), line([2.5, 36])",
 "bishop": FOOT + ", spline([[5.6, 9], [4, 15]]), line([7, 16.6]), line([4, 18]), spline([[6.6, 22], [5, 27], [2.5, 31]]), line([2.5, 36])",
 "queen":  FOOT + ", spline([[6, 9], [4.4, 17]]), line([7.4, 18.6]), line([4.6, 20]), spline([[5.6, 25], [8.6, 30]]), line([6.5, 30]), line([4, 28.6]), line([2.5, 28.6]), line([2.5, 36])",
 "king":   FOOT + ", spline([[6.4, 9], [5, 18]]), line([8, 19.6]), line([5.2, 21]), line([7.6, 29]), line([6, 31.4]), line([2.5, 32.4]), line([2.5, 36])",
}
extra = {
 "rook": "  // Battlements\n  sketch gaps_plan on xy(28) { gaps = repeat(rect(20, 3), at: [[0, 0]]) + rect(3, 20) - circle(d: 11) }\n  gaps = cut(gaps_plan, depth: 3.2)\n",
 "knight": "  // The horse's head\n  sketch head_plan on xz(4) { head = round(polygon([[-7, 5], [6.5, 5], [5, 12], [2, 15.5], [8.5, 15], [10, 18.6], [4.5, 25], [2.6, 29], [-1.6, 27.6], [-6.6, 21], [-7.6, 13]]), 1.2) }\n  head = extrude(head_plan, 8, down: true)\n  sketch eye_plan on head.front { eye = circle(d: 1.8, center: [3, 21]) }\n  eye = cut(eye_plan, depth: 0.6)\n",
 "bishop": "  // The mitre's slit\n  sketch slit_plan on xz { slit = polygon([[2.8, 23], [9, 27.5], [9, 28.9], [2.8, 24.4]]) }\n  slit = cut(slit_plan, depth: 14, both: true)\n",
 "queen": "  // Points of the crown\n  sketch notch_plan on xy(31) { notches = spin(circle(d: 3.6, center: [8.8, 0]), count: 8) }\n  notches = cut(notch_plan, depth: 3)\n",
 "king": "  // A cross on each side of the crown\n  sketch cross_plan on xz { cross = rect(1.6, 6, center: [0, 25.4]) + rect(4.4, 1.6, center: [0, 26.4]) }\n  cross = cut(cross_plan, depth: 30, both: true)\n",
}
MZ = 0.6   # plastic under a piece's magnet
extra["king"] = "  // A cross on top of the crown's rim, seen from the front and back\n  sketch cross_plan on xz(8) { cross = rect(1.8, 6.4, center: [0, 25.6]) + rect(4.8, 1.8, center: [0, 26.6]) }\n  cross = extrude(cross_plan, 16, down: true)\n"
for side, colr in (("ivory", "#f3ecda"), ("red", "#9c2a26")):
    for n, p in prof.items():
        w(f"{n}_{side}.part.txt", f'''
partdown 2
part "{n.capitalize()}, {side}" {{
  material "PETG"
  color "{colr}"
  made by print(walls: 3, infill: 100)
  // Every piece is 45 high and ends in the same 10 mm knob, so one grip fits all of them
  // The hollow in the foot is a closed pocket for the magnet. Pause the print at {MZ+MT+.2:g} mm, drop it in, and carry on. Its roof slopes, so it needs no support
  sketch half on xz {{ half = path({p}, arc([0, 45.3301], center: [0, 40.3301], way: ccw)) - polygon([[-1, {MZ}], [{MD/2+.1:g}, {MZ}], [{MD/2+.1:g}, {MZ+MT+.2:g}], [0.4, {MZ+MT+.2+MD/2-.3:g}], [-1, {MZ+MT+.2+MD/2-.3:g}]]) }}
  body = revolve(half, axis: y)
{extra.get(n, "")}{F("seat", "[0, 0, 0]")}{F("magnet_at", f"[0, 0, {MZ+MT}]")}}}''')

BTNS = [f"button_{k[0]}" for k in BTN]
def main():
    m = ['partdown 2', 'assembly "Two-arm chess robot" {', '  use table = part("table.part")', *[f'  use board_{s}_{n} = part("board_{s}_{n}.part")' for s in ("ivory", "red") for n in ("left", "right")], '  use tiles = part("tile.part", copies: 32)', '  use trays = part("tray.part", copies: 4)', *[f'  use {n} = part("{n}.part")' for n in ("console", "console_lid", "buck", "pico", "switch", "fuse", "socket", *BTNS)], '  use switched_12v = part("lever_5.part")', '  use minus = part("lever_5.part")', '  use adapters = part("adapter.part", copies: 2)', '  use feet = part("foot.part", copies: 5)', '  use lid_screws = part("m3_flat.part", copies: 4)', 
         ]
    def at(n, target, o, x="[1, 0, 0]"): m.extend([f'  frame {n} = place(origin: {o}, z: [0, 0, 1], x: {x})', f'  joint {n}_seat = fixed({n}, {target}, same_way: true)'])
    for i, (x, y) in enumerate(((-189, -70), (189, -70), (-189, 70), (189, 70))): at(f"tray_{i}", f"trays[{i}].top", f"[{x}, {y}, 0]")
    for s, xd in (("ivory", "[1, 0, 0]"), ("red", "[-1, 0, 0]")):
        for n in ("left", "right"): at(f"quarter_{s}_{n}", f"board_{s}_{n}.middle", "[0, 0, 0]", xd)
    for k, (x, y) in enumerate([(x, y) for i, x in enumerate(c) for j, y in enumerate(c) if (i+j) % 2]): at(f"tile_{k}", f"tiles[{k}].top", f"[{x:g}, {y:g}, 0]")
    at("console_place", "console.base", "[0, 0, 0]")
    for i, (p, q) in enumerate([("console.lid", "console_lid.seat"), ("console_lid.switch", "switch.seat"), *[(f"console_lid.button_{i}", f"{b}.seat") for i, b in enumerate(BTNS)], ("console.adapter_0", "adapters[0].seat"), ("console.adapter_1", "adapters[1].seat"), ("console.buck", "buck.seat"), ("console.pico", "pico.seat"), ("console.fuse", "fuse.seat"), ("console.socket", "socket.seat"), ("console.switched", "switched_12v.seat"), ("console.minus", "minus.seat")] + [(f"console_lid.screw_{i}", f"lid_screws[{i}].seat") for i in range(4)] + [(f"table.foot_{i}", f"feet[{i}].seat") for i in range(5)]):
        m.append(f"  joint set_{i} = fixed({p}, {q}, same_way: true)")
    m.append('  // The arms face each other across the board')
    m.append('  use ivory_arm = assembly("arm_ivory.asm", shoulder_at: SH1 deg, elbow_at: EL1 deg, lift_at: 55, grip_at: 0 deg)')
    m.append('  use red_arm = assembly("arm_red.asm", shoulder_at: SH2 deg, elbow_at: EL2 deg, lift_at: 55, grip_at: 0 deg)')
    at("ivory_place", "ivory_arm.column.foot", f"[0, -{YB}, -12]"); at("red_place", "red_arm.column.foot", f"[0, {YB}, -12]", "[-1, 0, 0]")
    m.append('  // Washers and nuts under the base board')
    m.append('  use washers = part("washer_m5.part", copies: 8)'); m.append('  use nuts = part("nut_m5.part", copies: 8)')
    for i in range(8):
        a = f'{("ivory", "red")[i//4]}_arm.bolts[{i%4}]'
        for n, z in (("washers", -25), ("nuts", -26)): m.append(f"  joint {n}_{i} = fixed({a}.seat, {n}[{i}].seat, same_way: true, offset_a: place(origin: [0, 0, {z}], z: [0, 0, 1]))")
        m.append(f"  fit nut_thread_{i} = threaded({a}, nuts[{i}])")
    m.append('  // A magnet under each square and tray slot, all the same way up')
    m.append('  use square_magnets = part("magnet.part", copies: 64)'); m.append('  use tray_magnets = part("magnet.part", copies: 32)')
    for q, (s, n) in enumerate((s, n) for s in ("ivory", "red") for n in ("left", "right")):
        for i in range(16): m.append(f"  joint square_magnet_{q*16+i} = fixed(board_{s}_{n}.magnet_{i}, square_magnets[{q*16+i}].top, same_way: true)")
    for q in range(4):
        for i in range(8): m.append(f"  joint tray_magnet_{q*8+i} = fixed(trays[{q}].magnet_{i}, tray_magnets[{q*8+i}].top, same_way: true)")
    m.append('  // The pieces stand loose on their squares, each with a magnet sealed in its foot')
    back = "rook knight bishop queen king bishop knight rook".split(); cnt = {}
    for side, yb, yp, x in (("ivory", c[0], c[1], "[1, 0, 0]"), ("red", c[7], c[6], "[-1, 0, 0]")):
        for n, k in (("king",1),("queen",2),("rook",2),("bishop",2),("knight",2),("pawn",8)): m.append(f'  use {side}_{n} = part("{n}_{side}.part", copies: {k})' if k > 1 else f'  use {side}_{n} = part("{n}_{side}.part")')
        m.append(f'  use {side}_magnets = part("magnet.part", copies: 17)')
        lst = [(n, c[i], yb) for i, n in enumerate(back)] + [("pawn", c[i], yp) for i in range(8)] + [("queen", (-206.5 if side == "ivory" else 206.5), -122.5 if side == "ivory" else 122.5)]
        for n, px, py in lst:
            k = cnt.get((side,n), 0); cnt[side,n] = k+1
            ref = f"{side}_{n}" + ("" if n == "king" else f"[{k}]")
            at(f"{side}_{n}_{k}_at", f"{ref}.seat", f"[{px:g}, {py:g}, 0]", x)
            j = cnt.get(side, 0); cnt[side] = j+1
            m.append(f"  joint {side}_magnet_{j} = fixed({ref}.magnet_at, {side}_magnets[{j}].top, same_way: true)")
    m.append("  fit lid_threads = threaded(lid_screws, console)")
    m.append("}")
    from math import isfinite
    t = "\n".join(m)
    for k, v in PARK.items(): t = t.replace(k + " deg", f"{v:g} deg")
    w("main.asm.txt", t)
from math import atan2, acos, hypot, degrees
def ik(x, y):  # target in one arm's own axes, from its shoulder; the elbow stays on the arm's right
    a = degrees(acos(hypot(x, y) / (2 * L))); return degrees(atan2(y, x)) - a, 2 * a
s, e = ik(17.5, -87.5 + YB)
PARK = {"SH1": round(s, 3), "EL1": round(e, 3), "SH2": -50, "EL2": 100}
main()
w_json = lambda n, d: (P / n).write_text(json.dumps(d, indent=1))
w_json("design.json", {"v":1,"createdOnFiles":{"v":1,"at":"2026-12-24T16:20:00Z"},"title":"Two-arm chess robot","units":"engineering","couldInjure":True,"risks":[],"suggest":[{"title":"Check reach","about":"Every square and tray slot"}]})
mm_ = lambda p: [f"{x:g} mm" if x else 0 for x in p]
nt_ = lambda p: [f"{x} N" if x else 0 for x in p]
def force(name, face, n, through=None, **k): return {"name": name, "faces": [mm_(face)], "force": nt_(n), **({"through": mm_(through)} if through else {}), **k}
def sag(f, title, body, clamp, forces):
    # the time counts as ten years without a rest
    w_json(f + ".test.txt", {"title": title, "format": "5.0", "body": body, "target": 2, "maxDeflection": "1 mm", "loadDuration": "315576000 s", "down": [0, 0, -1], "clamps": [clamp], "forces": forces})
def upper_sag(f, title, elbow, n, x):
    sag(f, title, "ivory_arm.upper", {"name": "Shoulder hub", "faces": [mm_((19, 19, 98))], "between": {"x": ["-22 mm", "22 mm"]}},
        [force("Elbow servo and cap", (180, 20, 167), elbow, supports=False), force("Forearm, head and piece", (213.55, 0, 110), (0, 0, -n), (x, 0, 90), supports=False)])
def forearm_sag(f, title, n):
    sag(f, title, "ivory_arm.forearm", {"name": "Elbow bearings", "faces": [mm_((12.5, 0, 110))]}, [force("Lift head and piece", (139, 0, 145), (0, 0, -n), (195, 0, 90))])
# "(edited)": the loads set by hand on the design page. Keep them
upper_sag("upper_sag", "Upper arm sag (edited)", [0, 0.131543723, -0.78911105], 5.95, 320)
forearm_sag("forearm_sag", "Forearm sag (edited)", 0.4)
# The weights that these parts really have in this design
upper_sag("upper_real", "Upper arm, own load", [0, 0, -1.05], 4.3, 300)
forearm_sag("forearm_real", "Forearm, own load", 1.9)

# ---------------------------------------------------------------- Try it: a whole short game
PK = (-50.0, 100.0)
class Play:
    def __init__(s): s.t = 0; s.steps = []; s.n = {}
    def tgt(s, arm, p): x, y = p; return ik(x, y + YB) if arm == "ivory" else ik(-x, YB - y)
    def d(s, arm, j, v, dur, **k): s.steps.append({"t": round(s.t, 2), "for": dur, "drive": f"{arm}_arm.{j}", "to": round(v, 3), **k})
    def swing(s, arm, q, dur, **k):
        s.d(arm, "shoulder", q[0], dur, **k); s.d(arm, "elbow", q[1], dur); s.t += dur + .15
    def lift(s, arm, v, dur=.6): s.d(arm, "lift", v, dur); s.t += dur + .1
    def grip(s, arm, v, dur=.3): s.d(arm, "grip", v, dur); s.t += dur + .1
    def move(s, arm, a, b, home=True, **k):
        if arm not in s.n: s.n[arm] = 1; s.d(arm, "grip", 24, .4, **k); k = {}
        s.swing(arm, s.tgt(arm, a), 1.0, **k); s.lift(arm, 0); s.grip(arm, 0); s.lift(arm, 55)
        s.swing(arm, s.tgt(arm, b), 1.0); s.lift(arm, 0); s.grip(arm, 24); s.lift(arm, 55)
        if home: s.swing(arm, PK, .9)
at_ = lambda q: (c["abcdefgh".index(q[0])], c[int(q[1]) - 1])
def play(button, moves):
    g = Play(); g.t = .2; k = {"button": button, "restarts": True}
    for arm, a, b, take in moves:
        if take: g.move(arm, at_(b), take, home=False, **k); k = {}
        g.move(arm, at_(a), at_(b), **k); k = {}
        g.t -= .6   # the other arm sets off while this one swings home
    g.t += .6; return g
mate = play("Play the game", (("ivory","f2","f3",0),("red","e7","e5",0),("ivory","g2","g4",0),("red","d8","h4",0)))
take = play("Play the moves", (("ivory","e2","e4",0),("red","d7","d5",0),("ivory","e4","d5",(171.5, -17.5))))
START = {"ivory": (PARK["SH1"], PARK["EL1"], 55, 0), "red": (PARK["SH2"], PARK["EL2"], 55, 0)}
def held(g):
    """each servo holds its joint until its next move, as a powered servo does"""
    st = [{"t": 0, "for": .1, "drive": f"{a}_arm.{j}", "to": v} for a, q in START.items() for j, v in zip(("shoulder","elbow","lift","grip"), q)] + g.steps
    for i, x in enumerate(st):
        nx = [y["t"] for y in st[i+1:] if y["drive"] == x["drive"]]
        x["hold"] = round(nx[0] - x["t"] - x["for"], 2) if nx else 999
        assert x["hold"] >= 0, x
    return st
allp = [f"{s}_{n}" for s in ("ivory", "red") for n in ("king","queen","rook","bishop","knight","pawn")]
piece = [{"cylinder": [22, 4.6], "at": [0, 0, 2.3]}, {"cylinder": [12, 24], "at": [0, 0, 16]}, {"cylinder": [5, 10], "at": [0, 0, 32]}, {"ball": 10, "at": [0, 0, 40.3]}]
one = Play(); one.t = .2; one.move("ivory", at_("e2"), at_("e4"), button="Move the pawn"); one.t += .6; one.move("ivory", at_("e4"), at_("e2"), button="Take it back")
off = Play(); off.t = .2; off.move("ivory", at_("e2"), (at_("e4")[0] + 5, at_("e4")[1]), button="Put it down 5 mm off")
J = {f"{a}_arm.{j}": {"sound": "motor"} for a in ("ivory", "red") for j in ("shoulder","elbow","lift","grip")}
def tip(s):
    pr = lambda pts, h, z: {"prism": [[x, -s*y] for x, y in pts], "width": h, "at": [0, 0, z], "turn": [90, 0, 0]}
    bx = lambda x0, x1, y0, y1, z0, z1: {"box": [x1-x0, y1-y0, z1-z0], "at": [(x0+x1)/2, s*(y0+y1)/2, (z0+z1)/2]}
    return [bx(-4, 4, -6, 2, -23, -8), bx(-4, 16, -2.5, 6.2, -34, -30.3), bx(-4, 16, -2.5, 3.7, -30.3, -23),
            pr([(-4, 3.7), (2.4, 3.7), (-3.4, 8.4), (-4, 8.4)], 7.3, -26.65), pr([(16, 3.7), (9.6, 3.7), (15.4, 8.4), (16, 8.4)], 7.3, -26.65)]
w_json("try_it.tab.txt", {"title": "Try it", "show": "world", "format": "3.155", "physics": 8, "result": "simulated",
 "about": "Both arms play the shortest possible game, 1.f3 e5 2.g4 Qh4 mate. The physics moves the pieces, which are held only by the fingers and centered by magnets. The moves are scripted: no chess program is running here.",
 "place": "dining_table",
 "design": {"fixed": True, "loose": allp, "standIns": {f"{a}_arm.finger_{f}": tip(s) for a in ("ivory", "red") for f, s in (("a", 1), ("b", -1))} | {n: piece for n in allp}},
 "joints": J,
 # a scene takes 120 magnets, so of the tray slots only the three that the scenes use
 "magnets": {n: {} for n in ("square_magnets", "ivory_magnets", "red_magnets", "tray_magnets[0]", "tray_magnets[11]", "tray_magnets[31]")},
 "camera": {"from": [38, 34], "at": [0, 0, 70], "span": 800},
 "scenes": [
  {"title": "Shortest game", "seconds": round(mate.t + 1, 1), "expect": ["red_queen[0] on board_ivory_right", "ivory_pawn[6] on board_ivory_right"], "steps": held(mate)},
  {"title": "A capture", "seconds": round(take.t + 1, 1), "expect": ["red_pawn[3] on trays"], "steps": held(take)},
  {"title": "One move", "seconds": round(one.t + .5, 1), "expect": ["ivory_pawn[4] on board_ivory_right"], "camera": {"from": [-60, 20], "at": [20, -60, 95], "span": 330}, "steps": held(one)},
  {"title": "Magnets center a piece", "seconds": round(off.t + .5, 1), "expect": ["ivory_pawn[4] on board_ivory_right"], "camera": {"from": [-60, 20], "at": [20, -40, 95], "span": 330}, "steps": held(off)}]})
print("game", round(mate.t, 1), round(take.t, 1))

# ---------------------------------------------------------------- Build it
A_ = "ivory_arm."
from math import cos, sin, radians
def turned(v): q = radians(PARK["SH1"] + PARK["EL1"]); return [round(v[0]*cos(q) - v[1]*sin(q), 4), round(v[0]*sin(q) + v[1]*cos(q), 4), 0]
FX, FY = turned((1, 0)), turned((0, 1))   # the forearm's own directions, as the arm stands
def add(names, on, frm, **k): return {"add": [A_+n for n in names] if isinstance(names, list) else A_+names, "on": A_+on, "from": frm, **k}
sc = lambda *i: [f"flat_screws[{j}]" for j in i]
w_json("build_it.tab.txt", {"title": "Build it", "about": "Print, buy and put together both arms, the board and the console", "show": "build", "format": "3.155",
 "buy": [
  {"name": "{material} filament", "parts": ["column.part","upper.part","forearm.part","head.part","elbow_cap.part","gear_cover.part","face_plate.part","gripper_cover.part","rack_guard.part","column_red.part","upper_red.part","forearm_red.part","head_red.part","elbow_cap_red.part","gear_cover_red.part","face_plate_red.part","gripper_cover_red.part","rack_guard_red.part","hub.part","inlay.part","plug.part","servo_plate.part","joint_cover.part","finger_a.part","finger_b.part","pinion.part","servo_prop.part","rail.part","carriage.part","spacer_shoulder.part","spacer_elbow.part","console.part","console_lid.part","tray.part","tile.part","board_ivory_left.part","board_ivory_right.part","board_red_left.part","board_red_right.part"] + [f"{n}_{s}.part" for s in ("ivory","red") for n in prof], "note": "About {grams as mass} in all. Six colors: ivory, red, brass, dark brown, cream and dark green", "inputs": ["material = PETG"]},
  {"name": "18 mm birch plywood, 480 x 610 mm or larger", "parts": ["table.part"], "count": 1},
  {"name": "Dark green paint or stain, and clear varnish"},
  {"name": "M3 x 8 socket screws, for the elbow caps", "count": 8},
  {"name": "M2 x 8 self-tapping screws, for the big servos", "count": 8},
  {"name": "4 x 16 mm countersunk wood screws", "count": 11, "note": "Eight for the board, three for the console"},
  {"name": "12 V, 6 A power supply with a 5.5 x 2.1 mm plug", "count": 1},
  {"name": "Red and black stranded wire, 1 mm2", "note": "2 m of each, for the 12 V and 6 V power"},
  {"name": "Insulated blade connectors", "count": 3, "note": "To fit the power switch's blades, often 4.8 mm"},
  {"name": "Jumper leads with one female end, 200 mm", "count": 11, "note": "From the button board to the buttons. Sold in packs of 20 or 40"},
  {"name": "Resistors, 220 ohm, 1/4 W", "count": 5, "note": "One for each button's light. Without it the light can burn out"},
  {"name": "3-core servo cable, 0.5 mm2", "note": "8 m, for all four servo lines. Each core up to 1.9 mm thick"},
  {"name": "USB-C leads, to the computer", "count": 2},
  {"name": "Micro-USB data lead, to the computer", "count": 1, "note": "For the button board. A charging-only lead does not work"},
  {"name": "Two-part epoxy, heat-shrink tube, solder, adhesive cable clips, double-sided tape, light grease"}],
 "tools": ["3D printer with a bed of at least 220 x 220 mm", "Saw, or a store that cuts plywood", "Drill with 2.5, 4, 5.5, 8 and 16 mm bits", "Hex keys: 2, 2.5, 3 and 4 mm", "Small Phillips screwdriver", "8 mm wrench", "Soldering iron", "Multimeter"],
 "inputs": ["table.thick = 18 mm"],
 "flexible": [f"{a}_arm.{n}" for a in ("ivory", "red") for n in (*CABLES, "lead_loop", "hose_shoulder", "hose_elbow")] + ["ivory_magnets", "red_magnets"],
 "before": [
  {"title": "Test the lift slide", "note": "Print the lift slide's test plate: one rail, and three carriages marked with one, two and three dots. Their gaps are 0.10, 0.15 and 0.20 mm.\nWith a trace of grease, slide each one 100 times. Keep the tightest that still slides freely, and set its gap in the Lift carriage before you print the rest.\nIf none runs well, buy two 100 mm MGN9 rails with MGN9C carriages. They fit the same holes."},
  {"title": "Check one servo against the prints", "note": "Print one elbow cap, one servo plate and the hub first.\nTry each on its servo. The big servo should slide in by hand, and its horn's four holes should meet the hub's.\nIf they don't, measure the servo and change the design before you print the rest."},
  {"title": "Mark the magnets", "note": "All 130 must face the same way up. Keep them in one stack, mark its top end with a pen, and take each magnet off with that end up.\nKeep loose magnets away from children and pets: swallowed magnets can pull together inside the body and kill. This is not a child's toy."},
  {"title": "Print the magnets into the pieces", "note": "Set a pause at 2.8 mm in your slicer, when the pockets are still open.\nPut one magnet in each pocket, marked end up, with a tiny drop of glue so the nozzle can't lift it. Then carry on: the next layers seal it in.\nTry one pawn first. Hold it over a loose magnet that lies marked end up: it should pull, not push."},
  {"title": "Number the servos and center them", "note": "Connect one servo at a time to a servo adapter and use the maker's software.\nBig servos take 12 V. Small servos take 6 V, never 12 V.\nBig servos: ivory shoulder 1, ivory elbow 2, red shoulder 3, red elbow 4.\nSmall servos: ivory lift 1, ivory grip 2, red lift 3, red grip 4.\nMove each to the middle of its travel, and label it."},
  {"title": "Put the program on the button board", "note": "Hold the Pico's button while you plug it into a computer, and copy MicroPython onto the drive that appears.\nThen copy the robot's button program onto it as main.py. The software guide says how."},
  {"title": "Glue on the small servos' horns", "note": "Unscrew the round white horns from the four small servos.\nEpoxy one into the recess of each driven finger and each lift gear, and let it set.\nKeep the glue out of the toothed middle."}],
 "making": [{"parts": ["table.part"], "steps": [
   {"title": "Cut the base board to size", "note": "470 x 600 mm. A store can make these cuts.\nRound the corners by tracing a cup about 56 mm wide.", "do": {"tool": "jigsaw", "on": "outline", "in": "clamps"}},
   {"title": "Drill the bolt and cable holes", "note": "Lay the two columns in place and mark through their holes: column centers are 450 mm apart, 75 mm in from the short edges.\nEight holes of 5.5 mm, two of 16 mm.", "do": {"tool": "drill", "on": "bolts + cable_holes", "in": "clamps"}},
   {"title": "Sand and paint the board", "note": "Round the top edge with sandpaper.\nTwo coats of green, then varnish.", "do": [{"tool": "sanding_block", "on": "edge"}, {"tool": "brush", "on": "all", "does": "coat"}]}]}],
 "steps": [
  {"title": "Screw in the shoulder servo", "note": "Slide a big servo up into the column, shaft up.\nPlug one lead of the big line into each of its sockets first.\nFrom above, drive two M2 x 8 screws through the ledge into it, then push on its horn.", "moves": [add("servo_shoulder", "column", "-z"), add("horn_shoulder", "servo_shoulder", "+z", by="press"), add(["plugs[0]", "plugs[1]"], "servo_shoulder", "-z"), add(["servo_screws[0]", "servo_screws[1]"], "column", "+z", by="screw")]},
  {"title": "Press in the shoulder bearings", "note": "One bearing down to the ledge, then the spacer, then the other bearing.\nPush only on the outer ring.", "moves": [add("bearings_shoulder[0]", "column", "+z", by="press"), add("spacer_shoulder", "column", "+z"), add("bearings_shoulder[1]", "column", "+z", by="press")]},
  {"title": "Fasten the hub to the servo", "note": "The horn's own middle screw goes in first.\nLower the brass hub through the bearings onto the horn. It should stop about 0.1 mm above it, so the screws pull it down.\nFour M3 x 12 screws, down the four deep holes.", "moves": [add("middle_screws[0]", "horn_shoulder", "+z", by="screw"), add("hub", "column", "+z"), add([f"horn_screws[{i}]" for i in range(4)], "hub", "+z", by="screw")]},
  {"title": "Bolt the column to the base", "note": "Put the prop under the servo, and feed the servo's lead down through the 16 mm hole.\nFour M5 x 35 bolts, with washers and nuts under the board.", "moves": [add("servo_prop", "column", "-z"), {"add": "table", "on": A_+"column", "from": "-z"}, add("bolts", "column", "+z", by="screw"), {"add": [f"washers[{i}]" for i in range(4)], "on": "table", "from": "-z"}, {"add": [f"nuts[{i}]" for i in range(4)], "on": "table", "from": "-z", "by": "screw"}]},
  {"title": "Screw on the rubber feet", "note": "One near each corner and one in the middle.", "moves": [{"add": "feet", "on": "table", "from": "-z", "by": "screw"}]},
  {"title": "Glue in the board's magnets", "note": "Turn the four quarters and four trays over. Push one magnet to the bottom of every hole with a pencil, on a drop of epoxy.\nThe marked end goes in first, so that it faces up once the board is turned back.\nCheck each with a finished piece from above before the glue sets.", "moves": [*[{"add": [f"square_magnets[{q*16+i}]" for i in range(16)], "on": b, "from": "-z"} for q, b in enumerate(("board_ivory_left", "board_ivory_right", "board_red_left", "board_red_right"))], *[{"add": [f"tray_magnets[{q*8+i}]" for i in range(8)], "on": f"trays[{q}]", "from": "-z"} for q in range(4)]]},
  {"title": "Screw down the chessboard", "note": "Set the four quarters midway between the columns, with a1 at the ivory arm's left.\nTwo wood screws in each, inside the pockets.", "moves": [{"add": ["board_ivory_left", "board_ivory_right", "board_red_left", "board_red_right"], "on": "table", "from": "+z"}]},
  {"title": "Add the light squares and trays", "note": "A small piece of double-sided tape under each.", "moves": [{"add": "tiles", "on": "board_ivory_left", "from": "+z"}, {"add": "trays", "on": "table", "from": "+z"}]},
  {"title": "Try the pieces on the board", "note": "Each should stand flat, and slide to the middle when you let go of it near there. If one jumps away, its magnet is upside down: print that piece again.\nOne spare queen for each side stands in a tray.\nThen put them all away until the arms are tested.", "moves": [{"add": [f"{s}_{n}" for s in ("ivory", "red") for n in ("king","queen","rook","bishop","knight","pawn")] + ["ivory_magnets", "red_magnets"], "on": "board_ivory_left", "from": "+z"}]},
  {"title": "Dock the console to the board", "note": "Butt it against the left edge, with its tongue under the board.\nThree wood screws from below.", "moves": [{"add": "console", "on": "table", "from": "-x"}]},
  {"title": "Tape in the electronics", "note": "Two servo adapters, the 6 V converter, the button board with its pins up, the fuse holder and two lever connectors, as shown.\nThe power socket goes in the back panel.", "moves": [{"add": ["adapters", "buck", "pico", "fuse", "minus", "switched_12v"], "on": "console", "from": "+z"}, {"add": "socket", "on": "console", "from": "+y"}]},
  {"title": "Fit the elbow servo", "note": "Drop a big servo into the upper arm, shaft down.\nFrom below, drive two M2 x 8 screws into it, then push on its horn.", "moves": [add("servo_elbow", "upper", "+z"), add("horn_elbow", "servo_elbow", "-z", by="press"), add(["servo_screws[2]", "servo_screws[3]"], "upper", "-z", by="screw")]},
  {"title": "Press in the elbow bearings", "note": "From below: bearing, spacer, bearing.", "moves": [add("bearings_elbow[0]", "upper", "-z", by="press"), add("spacer_elbow", "upper", "-z"), add("bearings_elbow[1]", "upper", "-z", by="press")]},
  {"title": "Mount the lift servo", "note": "Slide in a small servo and hold it with the brass plate and two M3 x 8 screws.\nFeed its lead out through the back.", "moves": [add("servo_lift", "forearm", FY), add("servo_plate", "forearm", FY, by="press"), add(sc(4, 5), "servo_plate", FY, by="screw")]},
  {"title": "Screw the rail to the forearm", "note": "Five M3 x 10 screws, straight into the printed tower. Their heads must sit below the rail's top.\nGrease the rail lightly.", "moves": [add("rail", "forearm", FX), *[add(f"rail_screws[{i}]", "rail", FX, by="screw") for i in range(5)]]},
  {"title": "Bolt the empty head to the carriage", "note": "Slide the printed carriage onto the rail from above, longer end up.\nFour M3 x 12 screws, through the open front. They cut their own thread, so stop when they are snug.\nSlide it up and down: it should run freely.\nWith a bought steel carriage, use M3 x 8 screws instead.", "moves": [add("carriage", "rail", "+z"), add("head", "carriage", FX), add("carriage_screws", "head", FX, by="screw")]},
  {"title": "Fit the grip servo", "note": "Slide the other small servo into the head.\nHold it with the face plate and two M3 x 8 screws, in the lower holes. The upper two stay empty for now.", "moves": [add("servo_grip", "head", FX), add("face_plate", "head", FX, by="press"), add(sc(2, 3), "face_plate", FX, by="screw")]},
  {"title": "Add the two fingers", "note": "Finger A goes on the servo, by its glued-in horn and the servo's own small screw. Finger B turns on the M4 x 16 screw.\nMesh the teeth so that the tips close together.\nTighten the M4 screw, then back it off until the finger moves freely.", "moves": [add(["horn_grip", "finger_a"], "head", FX), add("small_screws[1]", "finger_a", FX, by="screw"), add("finger_b", "head", FX), add("axle", "finger_b", FX, by="screw")]},
  {"title": "Close the gripper", "note": "Open and shut the fingers by hand first. They should move freely.\nPut the cover over the gears. Two M3 x 8 screws go down the holes in its brow.", "moves": [add("gripper_cover", "face_plate", FX), add(sc(0, 1), "gripper_cover", FX, by="screw")]},
  {"title": "Fit the lift gear and its cover", "note": "Set the lift servo to its middle and the head halfway up, then push on the brass gear so it meets the rack.\nFix its horn with the servo's own small screw. Add a little grease.\nTwo M3 x 8 screws hold the cover.", "moves": [add(["horn_lift", "pinion"], "servo_lift", FY), add("small_screws[0]", "pinion", FY, by="screw"), add("gear_cover", "forearm", FY), add(sc(6, 7), "gear_cover", FY, by="screw")]},
  {"title": "Cover the rack", "note": "Two M3 x 8 screws. The lip goes over the teeth, outside the gear.\nSlide the head up and down again. Nothing should rub.", "moves": [add("rack_guard", "head", FY), add(sc(8, 9), "rack_guard", FY, by="screw")]},
  {"title": "Join the small servos' leads", "note": "Do this on the bench. Cut the plugs off both servos' leads, and thread 1 m of 3-core cable in through the hole on top.\nPull them out through the window in the forearm's side. Solder red to red, black to black and white to white: the line and both leads.\nCover each joint with 3 mm heat-shrink, 10 mm long. Tuck the joints in and close the cover with one M3 x 8 screw.", "moves": [add("line_small_3", "forearm", "+z", by="route"), add("splices", "forearm", [round(-x, 4) for x in FY]), add(["lead_lift", "lead_grip_1"], "forearm", "+z", by="route"), add("joint_cover", "forearm", [round(-x, 4) for x in FY]), add(sc(10), "joint_cover", [round(-x, 4) for x in FY], by="screw")]},
  {"title": "Loop the grip servo's lead", "note": "Lead it out of the head's top, down beside the head, round a loop and up to the hole in the forearm's side.\nCover the loop with 5 mm spiral wrap. It rolls as the head moves, so check that nothing pulls or rubs over the full 55 mm.", "moves": [add("lead_grip_3", "head", "+z", by="route"), add(["lead_grip_2", "lead_loop"], "forearm", "+z", by="route")]},
  {"title": "Join the forearm to the elbow", "note": "Set the elbow servo to its middle and hold the forearm at a right angle to the upper arm.\nPush it up through the bearings. Four M3 x 12 screws from below, then press in the brass plug.", "moves": [add("middle_screws[1]", "horn_elbow", "-z", by="screw"), add("forearm", "upper", "-z"), add([f"horn_screws[{i}]" for i in range(4, 8)], "forearm", "-z", by="screw"), add("plug", "forearm", "-z", by="press")]},
  {"title": "Join the arm to the shoulder", "note": "Set the shoulder servo to its middle, and point the arm to the right as you face the board, then about 30 degrees toward the board.\nFour M4 x 20 screws go down into the hub.", "moves": [add("upper", "hub", "+z"), add("arm_screws", "upper", "+z", by="screw")]},
  {"title": "Run the two lines through the arm", "note": "Two 3-core cables come up through the base: the big line for both ST3215 servos, and the small line for both SC09 servos.\nThe small line is the cable that already hangs from the forearm. Thread it back along the arm.\nBoth go along the arm's channel, over the shoulder and through the column's side hole.\nThe big line ends in the elbow servo.", "moves": [add(["line_big_in", "line_big_1", "line_small_1"], "column", "+z", by="route"), add(["line_big_2", "line_small_2"], "upper", "+z", by="route"), add("plugs[2]", "servo_elbow", "+z")]},
  {"title": "Close the elbow and the arm", "note": "First thread the cables through the middle holes of both parts.\nFour M3 x 8 socket screws hold the elbow cap, over the plugs.\nPress in the brass inlay last. It hides the arm's screws and cables.", "moves": [add("elbow_cap", "upper", "+z"), add("cap_screws", "elbow_cap", "+z", by="screw"), add("inlay", "upper", "+z", by="press")]},
  {"title": "Wrap the cables in two arches", "note": "Cover the bare cables with spiral wrap, and push its ends into the holes.\nTurn each joint through its travel by hand. Nothing should pull tight.", "moves": [add("hose_elbow", "forearm", "+z", by="press"), add("hose_shoulder", "column", "+z", by="press")]},
  {"title": "Build the red arm the same way", "note": "Repeat the arm's steps with the red parts, facing the first arm.", "moves": [{"add": "red_arm", "on": "table", "from": "+z"}, {"add": [f"washers[{i}]" for i in range(4, 8)], "on": "table", "from": "-z"}, {"add": [f"nuts[{i}]" for i in range(4, 8)], "on": "table", "from": "-z", "by": "screw"}]},
  {"title": "Fit the power switch and buttons", "note": "The switch snaps in below the red line, with its on side toward the back.\nFrom the back: blue, green, yellow, white, red. Each clamps in with its own nut.", "moves": [{"add": "console_lid", "on": "console", "from": "+z"}, {"add": "switch", "on": "console_lid", "from": "+z", "by": "press"}, {"add": BTNS, "on": "console_lid", "from": "+z"}]},
  {"title": "Wire it, and test it", "note": "Power unplugged. Follow the Wire it tab, step by step. It shows every wire and the checks before first power.\nDon't plug any servo in until that tab says so.", "show": ["console", "pico", "buck", "adapters"]},
  {"title": "Test the power switch first", "note": "Keep hands clear of both arms.\nSwitch on: its light comes on. Switch off: the light goes out and both arms must go limp.\nDon't run the arms until this works. The switch is the only stop that works whatever the computer does, so keep it within reach.", "show": ["switch"]},
  {"title": "Close the lid", "note": "Four M3 x 8 screws.\nThe arms swing about 60 mm past the ends of the base, so leave that space clear.", "moves": [{"add": "lid_screws", "on": "console_lid", "from": "+z", "by": "screw"}]}]})
# ---------------------------------------------------------------- the Wire it tab
RED, BLK, YEL, ORG, WHT = "#c9201d", "#1d1f22", "#e0b020", "#e07b20", "#e9e6dc"
def wire(col, a, b, d=2.4, ends=("screw", "screw"), **k): return {"color": [col], "d": d, "ends": list(ends), "from": a, "to": b, **k}
lev = lambda p, n, k: [p, round((k - (n - 1) / 2) * 5.6, 1), -9.3, 4]     # the k-th hole of a lever connector
SW, NEG = (lambda k: lev("switched_12v", 5, k)), (lambda k: lev("minus", 5, k))
blade = {"supply": ["switch", -6, 0, -25], "load": ["switch", 0, 0, -25], "ground": ["switch", 6, 0, -25]}
gp = lambda n: ["pico", 8.89, round(24.13 - 2.54*(n-1), 2), 12]     # pin n of the Pico, counted from its USB end
bt = lambda i, t: [BTNS[i], *{"a": (-4, 0), "b": (4, 0), "+": (0, 4), "-": (0, -4)}[t], -24.4]
adp = lambda i, s: [f"adapters[{i}]", -20.5, 11.5 if s == "+" else 6.5, 9]
bk = lambda e, s: ["buck", -22 if e == "in" else 22, 3 if s == "+" else -3, 10]
port = lambda i, k: [f"adapters[{i}]", 17.5, 8 if k else -8, 12]
C3 = [RED, BLK, WHT]
w_json("wire_it.tab.txt", {"title": "Wire it", "about": "Every wire, one at a time, with the checks before first power", "show": "build", "format": "3.155", "flexible": ["ivory_magnets", "red_magnets", "square_magnets", "tray_magnets"],
 "tools": ["Wire stripper", "Small screwdriver", "Crimp tool for blade connectors", "Soldering iron", "Multimeter"],
 "before": [
  {"title": "Read this before you start", "note": "Keep the power supply out of the wall until a step says otherwise.\nHave someone who knows electronics check your wiring before first power.\nTerminals on your boards may sit elsewhere than shown here. Go by the words printed on them."},
  {"title": "Know the colors", "note": "Red: 12 V. Black: minus, shared by everything.\nOrange: 6 V, for the small servos only.\nYellow: buttons. White: their lights. Jumper leads come in many colors, so label yours.\nUse red wire with orange tape at both ends for the 6 V one."}],
 "steps": [
  {"title": "Set out the open console", "note": "Two servo adapters, the converter, the button board with its pins up, the fuse holder and two lever connectors, held with double-sided tape.\nThe power socket goes in the back panel.", "moves": [{"on": "console", "up": "+z"}, {"add": ["adapters", "buck", "pico", "fuse", "minus", "switched_12v"], "on": "console", "from": "+z"}, {"add": "socket", "on": "console", "from": "+y"}]},
  {"title": "Fit the switch and buttons in the lid", "note": "The switch snaps in, with its on side toward the back. The buttons clamp in with their own nuts: from the back blue, green, yellow, white, red.\nKeep the lid beside the console, and give its wires 200 mm to spare, so that it can open later.", "moves": [{"on": "console_lid", "up": "+z"}, {"add": ["switch", *BTNS], "on": "console_lid", "from": "+z"}]},
  {"title": "Set the converter to 6.0 volts", "note": "Do this before anything joins its output.\nFeed 12 V to its IN + and IN - only, and measure OUT with the multimeter.\nTurn its little screw until it reads 6.0 V. Then unplug it and take the 12 V off again.", "show": ["buck"]},
  {"title": "Socket to fuse to switch", "note": "Red, 1 mm2: socket's center contact to one side of the fuse holder.\nRed: other side of the fuse to the switch's supply blade.\nThese two wires keep 12 V when the switch is off, so unplug the supply before you work inside.", "wires": [wire(RED, ["socket", 1.5, 0, -18], ["fuse", -18, 0, 6], ends=("solder", "solder")), wire(RED, ["fuse", 18, 0, 6], blade["supply"], ends=("solder", "plug"))]},
  {"title": "Socket minus to the black connector", "note": "Black, 1 mm2: socket's outer contact to the first 5-way connector.\nMark it with black tape. Every minus meets here.", "wires": [wire(BLK, ["socket", -1.5, 0, -18], NEG(0), ends=("solder", "plug"))]},
  {"title": "Switch to the red connector", "note": "Red, 1 mm2: the switch's load blade to the second 5-way connector. Mark that one with red tape. Everything on it is dead when the switch is off.\nBlack: the switch's ground blade to the black connector, for its light.\nThe blades' order differs between switches, so go by the drawing that came with yours.", "wires": [wire(RED, blade["load"], SW(0), ends=("plug", "plug")), wire(BLK, blade["ground"], NEG(1), ends=("plug", "plug"))]},
  {"title": "Power the 12 volt adapter", "note": "This is the one for the four big servos. Label it 12 V.\nRed: red-taped connector to + on its green terminal.\nBlack: black connector to -.", "wires": [wire(RED, SW(1), adp(0, "+"), ends=("plug", "screw")), wire(BLK, NEG(2), adp(0, "-"), ends=("plug", "screw"))]},
  {"title": "Power the 6 volt adapter", "note": "Label it 6 V. Its small servos must never get 12 V.\nRed: red-taped connector to converter IN +. Black: black connector to IN -.\nOrange: OUT + to the second adapter's +. Black: OUT - to its -.", "wires": [wire(RED, SW(2), bk("in", "+"), ends=("plug", "screw")), wire(BLK, NEG(3), bk("in", "-"), ends=("plug", "screw")), wire(ORG, bk("out", "+"), adp(1, "+")), wire(BLK, bk("out", "-"), adp(1, "-"))]},
  {"title": "Join the buttons' grounds", "note": "On every button, one switch pin and the light's - pin go to ground.\nRun one thin black wire from pin to pin past all five buttons, and from there to the button board's pin 3, marked GND.\nThis is the button board's own ground. It does not go to the black connector.", "wires": [wire(BLK, gp(3), bt(0, "a"), d=1.3, ends=("plug", "solder")), *[w_ for i in range(5) for w_ in ([wire(BLK, bt(i, "a"), bt(i, "-"), d=1.3, ends=("solder", "solder"))] + ([wire(BLK, bt(i, "-"), bt(i+1, "a"), d=1.3, ends=("solder", "solder"))] if i < 4 else []))]]},
  {"title": "Wire the five buttons", "note": "Solder a jumper lead to each button's other switch pin, and push its plug on the button board.\nSET UP to GP2, START to GP3, PAUSE to GP4, RESET to GP5, RELEASE to GP6.\nWith its pins up, the names are printed beside them.", "wires": [wire(YEL, bt(i, "b"), gp(n), d=1.3, ends=("solder", "plug")) for i, n in enumerate((4, 5, 6, 7, 9))]},
  {"title": "Wire the five lights", "note": "Solder a 220 ohm resistor to each light's + pin, then a jumper lead to the resistor. Cover both joints with heat-shrink.\nSET UP to GP10, START to GP11, PAUSE to GP12, RESET to GP13, RELEASE to GP14.\nThese pins carry 3.3 V. Never let 12 V touch this board: it would also reach the computer.", "wires": [wire(WHT, bt(i, "+"), gp(n), d=1.3, ends=("solder", "plug")) for i, n in enumerate((14, 15, 16, 17, 19))]},
  {"title": "Check it with the power off", "note": "Pull every wire gently.\nWith the multimeter on beep: no beep between the red-taped and black connectors, between + and - on either adapter, or between the button board's GND and anything red.\nAcross the switch's supply and load blades: a beep when on, none when off.", "show": ["switch", "adapters", "minus", "switched_12v", "pico"]},
  {"title": "First power, with no servos", "note": "Leave the USB leads off. Switch off, then plug in the supply. Nothing should light.\nSwitch on: the switch lights.\nMeasure 12 V on the first adapter, and 6.0 V on the second, with + and - the right way round.\nSwitch off: its light goes out and both adapters fall to 0 V.\nIf anything differs, unplug it and stop here.", "show": ["switch", "adapters"]},
  {"title": "Make the four servo lines", "note": "Unplug the supply.\nCut a servo lead in half and solder 3-core cable between the halves. Cover each joint with heat-shrink.\nJoin each pin to the same pin at the other end. Check with the multimeter, and don't trust the colors.\nBig line: shoulder, then elbow. Small line: lift, then grip. Label both ends of each.", "show": ["adapters"]},
  {"title": "Plug in the ivory arm's lines", "note": "The lines run under the base board from the hole below the arm.\nBig line to the 12 V adapter. Small line to the 6 V adapter.\nMatch the three letters on the plug's side to those on the board.\nIf a board has only one free socket, chain the arms' lines together.", "moves": [{"add": "table", "on": "console", "from": "+x"}, {"add": [*[f"board_{s}_{n}" for s in ("ivory", "red") for n in ("left", "right")], "tiles", "trays", "square_magnets", "tray_magnets"], "on": "table", "from": "+z", "by": "press"}, {"add": [f"{s}_{n}" for s in ("ivory", "red") for n in ("king","queen","rook","bishop","knight","pawn")] + ["ivory_magnets", "red_magnets"], "on": "board_ivory_left", "from": "+z", "by": "press"}, {"add": "ivory_arm", "on": "table", "from": "+z"}, {"add": [*[f"washers[{i}]" for i in range(0, 4)], *[f"nuts[{i}]" for i in range(0, 4)]], "on": "table", "from": "-z"}, {"add": "feet", "on": "table", "from": "-z"}], "wires": [{"color": C3, "d": 1.3, "ends": ["attached", "plug"], "from": [-12.5, -227.6, -36], "via": [[-14, -224, -38.5], [-20, -170, -36.5], [-150, -60, -36], [-215, -29, -33.5], [-241.5, -29, -33], [-241.5, -34, -16]], "to": port(0, 0)}, {"color": [ORG, BLK, WHT], "d": 1.3, "ends": ["attached", "plug"], "from": [-12.5, -222.4, -36], "via": [[-12, -218, -38.5], [-10, -170, -36.5], [-150, -50, -36], [-215, -23, -33.5], [-241, -23, -33]], "to": port(1, 0)}]},
  {"title": "Plug in the red arm's lines", "note": "The same again, through the other opening.\nHold the cables to the board with adhesive clips, clear of the feet.", "moves": [{"add": "red_arm", "on": "table", "from": "+z"}, {"add": [*[f"washers[{i}]" for i in range(4, 8)], *[f"nuts[{i}]" for i in range(4, 8)]], "on": "table", "from": "-z"}], "wires": [{"color": C3, "d": 1.3, "ends": ["attached", "plug"], "from": [12.5, 227.6, -36], "via": [[11, 224, -38.5], [-4, 170, -36.5], [-150, 50, -36], [-215, 23, -33.5], [-241, 23, -33]], "to": port(0, 1)}, {"color": [ORG, BLK, WHT], "d": 1.3, "ends": ["attached", "plug"], "from": [12.5, 222.4, -36], "via": [[10, 218, -38.5], [-14, 170, -36.5], [-150, 60, -36], [-215, 29, -33.5], [-241, 29, -33]], "to": port(1, 1)}]},
  {"title": "Connect the computer", "note": "On each adapter, move the little jumper cap to B, for USB.\nOne USB-C lead from each goes out of the back slot to the computer, and so does the button board's micro-USB lead.\nIf the computer has too few ports, use a small USB hub.\nThen run the panel test in the software guide: it lights one button after the other.", "wires": [{"color": ["#3c4047"], "d": 4, "ends": ["plug", "attached"], "from": ["pico", 0, 27, 1.4], "via": [[-303, 10, -30], [-284, 60, -14], [-267, 88, -8]], "to": [-267, 135, -8]}, {"color": ["#3c4047"], "d": 4, "ends": ["plug", "attached"], "from": ["adapters[0]", -21, -8, 6], "to": [-259, 135, -8]}, {"color": ["#3c4047"], "d": 4, "ends": ["plug", "attached"], "from": ["adapters[1]", -21, -8, 6], "to": [-251, 135, -8]}]},
  {"title": "Test one arm, then switch it off", "note": "Keep hands clear. Every servo needs its own number first, set in Build it.\nPlug in and check that the maker's software finds servos 1 to 4 on each adapter.\nSwitch off: both arms must go limp.\nThe supply gives 6 A and one jammed big servo can take 2.7 A, so the program must limit their torque.", "show": ["switch"]},
  {"title": "Close the lid", "note": "Fold the wires in, away from the converter.\nFour M3 x 8 screws.", "moves": [{"add": "console_lid", "on": "console", "from": "+z"}, {"add": "lid_screws", "on": "console_lid", "from": "+z", "by": "screw"}]}]})

# ---------------------------------------------------------------- Arm details: what is inside, and how big
def wp(body, p):
    """a point given in the shoulder's (S), upper arm's (U), forearm's (F) or head's (H) own axes, where the design stands"""
    x, y, z = p; q1, q2 = radians(PARK["SH1"]), radians(PARK["SH1"] + PARK["EL1"])
    if body == "H": x += L - 6 + 6; z += 55
    if body in "FH": x, y = L*cos(q1) + x*cos(q2) - y*sin(q2), L*sin(q1) + x*sin(q2) + y*cos(q2)
    elif body == "U": x, y = x*cos(q1) - y*sin(q1), x*sin(q1) + y*cos(q1)
    return [f"{round(x, 3)} mm", f"{round(y - YB, 3)} mm", f"{round(z, 3)} mm"]
ON = {"S": "column", "U": "upper", "F": "forearm", "H": "head"}
def mk(body, p, q, more="", d=1):
    m = {"from": wp(body, p), "to": wp(body, q), "text": f"{{length as length:{d}}}" + (", estimate" if more else ""), "on": A_ + ON[body]}
    return {**m, "color": "orange"} if more else m
def tx(body, p, text, guess=False): return {"at": wp(body, p), "text": text, "on": A_ + ON[body], **({"color": "orange"} if guess else {})}
def row_(name, value, parts, note, look="home", marks=(), color=None, extra=(), **k):
    d_ = {"name": name, "value": value, "parts": [A_ + p for p in parts] + list(extra), "note": note, "look": look, "zoom": True, "marks": list(marks), "hide": OTHERS, "faint": "rest"}
    if color: d_["color"] = color
    return {**d_, **k}
GUESS = "orange"
PRINTED = ["column","upper","forearm","head","elbow_cap","gear_cover","face_plate","gripper_cover","rack_guard","hub","inlay","plug","servo_plate","joint_cover","finger_a","finger_b","pinion","servo_prop","spacer_shoulder","spacer_elbow","rail","carriage"]
SCREWS = ["bolts","arm_screws","horn_screws","rail_screws","cap_screws","carriage_screws","flat_screws","axle","servo_screws","small_screws","middle_screws"]
BIGL, SMALLL = ["line_big_in","line_big_1","line_big_2"], ["line_small_1","line_small_2","line_small_3","lead_lift","lead_grip_1","lead_grip_2","lead_grip_3"]
OTHERS = ["red_arm","table","board_ivory_left","board_ivory_right","board_red_left","board_red_right","tiles","trays","square_magnets","tray_magnets","ivory_magnets","red_magnets","console","console_lid","buck","pico","switch","fuse","socket","switched_12v","minus","adapters","feet","lid_screws",*BTNS] + [f"{s_}_{n}" for s_ in ("ivory","red") for n in prof] + [f"{n}[{i}]" for n in ("washers","nuts") for i in range(4, 8)]
def look_(body, v):   # a viewing direction, in a link's own axes
    a_, b_ = wp(body, v), wp(body, (0, 0, 0)); f_ = lambda q: float(q.split()[0]); return [round(f_(p) - f_(q), 3) for p, q in zip(a_, b_)]
g = True; WIDE = [0.35, -1, 0.45]
w_json("details.tab.txt", {"title": "Arm details", "about": "Every part inside one arm, with its size", "show": "model", "format": "4.158",
 "headline": "Inside one arm",
 "note": "Click a row to see its parts and sizes. Orange sizes are estimates: measure those on the real part first.",
 "look": WIDE, "hide": OTHERS, "faint": [A_ + p for p in PRINTED],
 "marks": [mk("U", (0, 0, 172), (L, 0, 172), d=0), mk("F", (0, 0, 58), (L, 0, 58), d=0), mk("S", (-90, 0, -12), (-90, 0, 180), d=0)],
 "rows": [
  {"name": "Lift", "slider": "ivory_arm.lift", "range": [0, "55 mm"], "start": "55 mm", "shownAs": "length"},
  row_("ST3215 servos", "2", ["servo_shoulder", "servo_elbow", "horn_shoulder", "horn_elbow"], "12 V. The maker gives the case, screw holes and shaft. The horn's height and the sockets' place are estimates.", [-0.5, -1, 0.35],
       [mk("S", (-35.11, -17, 18.5), (10.11, -17, 18.5), d=2), mk("S", (-39, -12.36, 18.5), (-39, 12.36, 18.5), d=2), mk("S", (-39, -14, 17), (-39, -14, 52)), mk("S", (0, -17, 55), (10.11, -17, 55), d=2),
        mk("S", (13, 0, 52), (13, 0, 53.125), g, d=1), mk("S", (-10, 0, 57), (10, 0, 57), d=0), tx("S", (-26, -8, 15), "Sockets' place, estimate", g)], "blue"),
  row_("SC09 servos", "2", ["servo_lift", "servo_grip", "horn_lift", "horn_grip"], "6 V. The maker gives the case and the splined shaft. The ears, the horn, the lead and the shaft's place are estimates.", look_("F", (-0.5, 1, 0.5)),
       [mk("F", (A-17.2, -10.7, 116), (A+6, -10.7, 116)), mk("F", (A-20, -10.7, 131.05), (A-20, -10.7, 118.95)), mk("F", (A+14, -10.7, 125), (A+14, 14.55, 125), d=2),
        mk("F", (A-21.7, 4.5, 134), (A+10.5, 4.5, 134), g), mk("F", (A-6.5, 16, 125), (A+6.5, 16, 125), g, d=0), mk("F", (A, 10, 137), (A+6, 10, 137), g, d=0)], "purple"),
  row_("6805-2RS bearings", "4", ["bearings_shoulder", "bearings_elbow"], "The two in each joint are held apart by a printed ring.", [-0.5, -1, 0.35],
       [mk("S", (-18.5, -21, 91), (18.5, -21, 91), d=0), mk("S", (-12.5, 0, 91), (12.5, 0, 91), d=0), mk("S", (-22, 0, 58), (-22, 0, 65), d=0), mk("S", (22, 0, 58), (22, 0, 82), d=0),
        mk("U", (L+22, 0, 100), (L+22, 0, 114), d=0)], "green"),
  row_("Lift slide", "printed", ["rail", "carriage"], "A bought MGN9 steel rail with an MGN9C carriage fits the same screws. Try the test print first, since nobody has worn one in yet.", look_("F", (1, -0.8, 0.4)),
       [mk("F", (L-49, -8, 62), (L-49, -8, 162), d=0), mk("F", (L-49, -4.7, 165), (L-49, 4.7, 165)), mk("F", (L-56, 7, 165), (L-49, 7, 165), d=0), mk("F", (L-49.5, 7, 72), (L-49.5, 7, 92), d=0),
        mk("H", (-42, 13, 62.5), (-42, 13, 106.5), d=0), mk("H", (-42, -10, 63), (-42, 10, 63), d=0)], "#6fb7c9"),
  row_("Screws, nuts, washers", "{parts.count:0}", SCREWS, "Threads are drawn plain, at full diameter. The nuts and washers sit under the base board, which is hidden here.", WIDE,
       [tx("S", (-36.8, -36.8, 4), "M5 x 35, nut, washer"), tx("U", (14.1, -14.1, 118), "M4 x 20"), tx("S", (5, -5, 69), "M3 x 12"), tx("U", (L+5, -5, 108), "M3 x 12"), tx("F", (L-50, 0, 152), "M3 x 10"), tx("U", (L+7, -16.6, 176), "M3 x 8"),
        tx("H", (-31, -7.5, 88), "M3 x 12"), tx("F", (A+7.4, -20, 125), "M3 x 8 countersunk"), tx("H", (9, 9, 66), "M4 x 16"), tx("S", (-8.3, -10.2, 60), "M2 x 8"), tx("U", (L-8.3, -10.2, 121), "M2 x 8"), tx("H", (0, -9, 66), "M2 x 4"), tx("S", (0, 0, 58), "M3 x 6")], "#5a6472", extra=[f"{n}[{i}]" for n in ("washers", "nuts") for i in range(4)]),
  row_("Big servos' line", "3 x 0.5 mm2", BIGL, "12 V, minus and signal. From the console to the shoulder servo, then on to the elbow servo.", WIDE, [], "red"),
  row_("Small servos' line", "3 x 0.5 mm2", SMALLL, "6 V, minus and signal. The small servos' own thinner leads are soldered to it in the forearm.", WIDE, [], "#e08a2c"),
  row_("Plugs", "3", ["plugs"], "Molex 5264, 3-pin, 2.5 mm between pins. Their width and depth are the maker's. How far they stand out is an estimate.", look_("U", (-1, 0.8, 0.5)),
       [mk("U", (L-26, 0.35, 169), (L-26, 10.25, 169)), mk("U", (L-27.95, 12, 167.5), (L-24.05, 12, 167.5)), mk("U", (L-30, 11, 161.5), (L-30, 11, 167.5), g, d=0)], "#d8b021"),
  row_("Solder joints", "3", ["splices"], "3 mm heat-shrink over each, behind a small cover in the forearm's side.", look_("F", (0.2, -1, 0.3)), [mk("F", (SPX, -14, 131), (SPX+10, -14, 131), d=0)], "#7a4a9a"),
  row_("Spiral wrap", "3", ["hose_shoulder", "hose_elbow", "lead_loop"], "8 mm over both joints, and 5 mm on the lift's loop. Real cable bends as the arm moves. Here each piece keeps one shape.", WIDE, [], "gray"),
  row_("Printed parts", "{parts.count:0}, {parts.mass as mass}", PRINTED, "The weight allows for infill.", WIDE, [], None, faint=[]),
 ]})
