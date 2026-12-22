"""Every size the printed parts need, in millimetres. No CAD library required.

Link lengths, base positions and outlines come from the PC software, so the parts and
the motion planner cannot drift apart. Heights are measured from the top of the play
surface (z = 0), with the arm level.

MEASURE marks sizes of bought parts that differ between makers. Check yours with a
caliper, change the number, and run ``python cad/build_parts.py`` again.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chess_robot import clearance  # noqa: E402
from chess_robot.config import RobotConfig  # noqa: E402
from chess_robot.trajectory import PuckModel  # noqa: E402

CONFIG = RobotConfig()
ARM = CONFIG.white_arm
L1, L2, L3 = ARM.link_1_mm, ARM.link_2_mm, ARM.link_3_mm

# Outlines shared with the motion planner.
JOINT_R = clearance.JOINT_RADIUS_MM
SHOULDER_R = clearance.SHOULDER_RADIUS_MM
LINK_HALF = clearance.LINK_HALF_WIDTH_MM
UPPER_ARM_HALF = clearance.UPPER_ARM_HALF_WIDTH_MM
TIP_R = clearance.TIP_RADIUS_MM
LOWER_HALF = clearance.LOWER_LINK_HALF_WIDTH_MM
TOOL_R = clearance.TOOL_RADIUS_MM
POST_R = clearance.BASE_POST_RADIUS_MM

# --- Servo: MG995 / MG996R, 40.7 x 19.7 x 42.9 mm. Drawings for clones differ. ------
SERVO_L, SERVO_W = 40.7, 19.7
SERVO_SHAFT_TO_END = 10.35  # MEASURE: shaft axis to the near end of the case
SERVO_FLANGE_L = 54.8  # MEASURE: over the mounting ears
SERVO_HOLES_L, SERVO_HOLES_W = 49.5, 10.0  # MEASURE: mounting hole spacing
SERVO_FLANGE_TO_BOSS = 10.0  # MEASURE: shaft-side face of the ears to the top of the case
SERVO_FLANGE_TO_TIP = 13.9  # MEASURE: the same face to the end of the splined shaft
SERVO_REAR = 29.0  # shaft-side face of the ears to the back of the case
SERVO_GAP = 0.4  # free space around the case, per side

# --- Horn: aluminium disc, 25 teeth, 20 mm, four M3 holes on a 14 mm circle. --------
HORN_D, HORN_H = 20.0, 4.5  # MEASURE: outer diameter, total height with its hub
HORN_CIRCLE = 14.0  # MEASURE
HORN_SCREW_HEAD = 1.7  # M3 button head; a taller socket head would touch the servo

# --- Bearings: two per joint. -------------------------------------------------------
BEARING_W = 7.0
BEARING_SPREAD = 8.0  # spacer between the two; more spread means less wobble
BEARING_FIT = 0.15  # printed hole is this much wider; adjust after the fit gauge
BOSS_FIT = 0.05  # printed boss is this much thinner; adjust after the fit gauge


@dataclass(frozen=True)
class Joint:
    """Bearing size of a joint, and the printed shapes that follow from it."""

    inner: float  # bearing bore
    outer: float  # bearing outside
    collar: float  # shoulder and cap that press on the inner rings only
    lip: float  # hole above the bearings: holds the outer ring, clears the collar
    housing: float  # radius of the bearing housing
    screws: float  # circle of the screws that hold the bearing ring

    @property
    def bore(self) -> float:
        return self.outer + BEARING_FIT

    @property
    def boss(self) -> float:
        return self.inner - BOSS_FIT


SMALL = Joint(25.0, 37.0, 30.0, 33.0, JOINT_R, 42.6)  # 6805-2RS: elbow and wrist
# 6808-2RS. The shoulder carries the whole arm, and droop there is felt 540 mm out.
LARGE = Joint(40.0, 52.0, 44.0, 45.2, SHOULDER_R, 57.0)

# --- Aluminium rod, 1/4 inch, glued into links 1 and 2: plastic alone sags. ---------
ROD_D = 6.35
ROD_HOLE = ROD_D + 0.25  # adjust after the fit gauge
ROD_1_FROM, ROD_1_L = 25.0, 158.0  # link 1: from the shoulder axis, between the bearings
ROD_1_Y, ROD_1_Z = 14.6, (33.0, 57.5)
ROD_2_FROM, ROD_2_L = -8.0, 176.0  # link 2: from the elbow axis, beside both hubs
ROD_2_Y, ROD_2_Z = 10.4, (12.4, 19.6)

# --- Magnet: 20 mm holding electromagnet, 15 mm high, M3 in the back. --------------
MAGNET_D, MAGNET_H = 20.0, 15.0
SENSOR_L, SENSOR_W, SENSOR_H = 10.2, 5.8, 7.0  # TCRT5000
SENSOR_OFFSET = 13.6  # magnet axis to sensor centre, towards the wrist
SENSOR_RECESS = 2.5  # sensor face above the magnet face: its best distance

# --- Pucks -------------------------------------------------------------------------
PUCK_D = PuckModel().puck_diameter_mm
PUCK_H = 4.0
STEEL_D, STEEL_T = 25.0, 1.0
PUCK_GAP = 1.2  # magnet face above the pucks it passes over

# --- Heights -----------------------------------------------------------------------
Z_MAGNET_FACE = PUCK_H + 0.1 + PUCK_GAP
SHIM_T, SHIMS = 0.5, 2  # under the magnet as drawn: add or remove to set the gap
Z_TOOL_PLATE = Z_MAGNET_FACE + MAGNET_H + SHIM_T * SHIMS
Z_LOWER_BOTTOM = 8.0  # link 2 passes over standing pucks
Z_LOWER_TOP = 24.0
Z_RING = 25.0  # the ring that closes each bearing housing hangs below the link
RING_T = 3.0
Z_UPPER = Z_RING + RING_T  # flat underside of links 1 and 3: the side on the print bed
Z_BEARING_1 = Z_UPPER
Z_BEARING_2 = Z_BEARING_1 + BEARING_W + BEARING_SPREAD
Z_BEARING_TOP = Z_BEARING_2 + BEARING_W
CAP_T = 4.0
Z_HORN_BOTTOM = Z_BEARING_TOP + CAP_T
Z_SERVO = Z_HORN_BOTTOM + HORN_H + 0.5 + SERVO_FLANGE_TO_BOSS
SPLINE_GRIP = Z_HORN_BOTTOM + HORN_H - (Z_SERVO - SERVO_FLANGE_TO_TIP)
Z_TIP_TOP = Z_UPPER + 17.0

# --- Board and frame ---------------------------------------------------------------
SURFACE_T = 6.0
SURFACE_W = CONFIG.table_width_mm + 2 * CONFIG.table_border_mm
SURFACE_H = CONFIG.table_height_mm + 2 * CONFIG.table_border_mm
BASE_Y = abs(ARM.base_y_mm)
BASE_TO_SURFACE = BASE_Y - SURFACE_H / 2
BASE_PLATE_W, BASE_PLATE_OUT = 104.0, 30.0
BASE_PLATE_T = SURFACE_T + 2.0
BASE_BOLT_CIRCLE = 27.0  # four M5 through the post: they clamp it and take the bending
BASEBOARD_W, BASEBOARD_H, BASEBOARD_T = 900.0, 650.0, 18.0
POST_X = 430.0  # camera posts, on the centre line, outside both arms' reach
CAMERA_H = 750.0

INSERT_D, INSERT_L = 4.0, 6.0  # M3 heat-set inserts
M3 = 3.4
