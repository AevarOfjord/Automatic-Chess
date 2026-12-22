"""Measure how precisely a real arm places its magnet, and what to do about it.

The operator drives nothing by hand: the arm visits a few printed targets many
times and the operator types where the tip landed. The error is then split into

* **scatter** - where the tip lands differs from visit to visit. Software cannot
  remove it; only better servos, less gear play or smaller pucks help.
* **offset** - the tip misses by the same amount every time. A per-joint
  calibration removes most of it, and this module computes that calibration.

Every target is approached with all three joints turning up and then with all
three turning down, because gear play only shows when the direction changes.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from .arm_path import ArmPathPlanner
from .config import ArmConfig, ArmId, RobotConfig
from .geometry import BoardLayout, JointPose, ScaraKinematics
from .trajectory import PuckModel

# Spread over near, far, left and right so every joint covers a wide range.
DEFAULT_TARGETS = ("a1", "h1", "d4", "e5", "a8", "h8")
APPROACH_DEG = 8.0
APPROACHES = ("up", "down")
JOINTS = ("shoulder", "elbow", "wrist")

# Spread expected before measuring: a servo horn can sit several degrees off,
# while a servo's degrees-per-microsecond is usually within a few percent.
_OFFSET_SIGMA_DEG = 5.0
_SCALE_SIGMA = 0.04
_READING_SIGMA_MM = 1.0

FIRMWARE_SKETCH = (
    Path(__file__).resolve().parent.parent
    / "firmware"
    / "esp32_arm_receiver"
    / "esp32_arm_receiver.ino"
)


@dataclass(frozen=True)
class Visit:
    target: str
    approach: str
    approach_pose: JointPose
    pose: JointPose


@dataclass(frozen=True)
class Reading:
    """Where the tip landed relative to the target centre (+x right, +y to Black)."""

    target: str
    approach: str
    pose: JointPose
    dx_mm: float
    dy_mm: float


@dataclass(frozen=True)
class JointFit:
    """Real angle = commanded + offset + scale * (commanded - mid)."""

    offset_deg: tuple[float, float, float]
    scale: tuple[float, float, float]


@dataclass(frozen=True)
class PrecisionReport:
    readings: int
    targets: int
    total_p95_mm: float
    scatter_p95_mm: float
    play_mm: float
    calibrated_p95_mm: float | None
    tight_gap_mm: float
    max_puck_mm: float
    puck_mm: float
    fit: JointFit | None


def tight_gap_mm(config: RobotConfig, puck_mm: float) -> float:
    """Free space on each side when a puck slides between two diagonal neighbours."""
    return config.square_size_mm / math.sqrt(2.0) - puck_mm


def plan_visits(
    config: RobotConfig, arm: ArmId, targets: tuple[str, ...], rounds: int
) -> list[Visit]:
    """Build the visit list; each target always uses the same joint pose."""
    cfg = config.arm(arm)
    layout = BoardLayout(config)
    planner = ArmPathPlanner(cfg)
    limits = (cfg.shoulder_limits_deg, cfg.elbow_limits_deg, cfg.wrist_limits_deg)
    poses: dict[str, JointPose] = {}
    run_ups: dict[str, float] = {}
    for target in targets:
        # Close to the parked arm there may only be room for a shorter run-up.
        for run_up in (APPROACH_DEG, APPROACH_DEG * 0.75, APPROACH_DEG * 0.5):
            pose = planner.pose_with_room(layout.square(target), run_up)
            if pose is not None:
                break
        if pose is None:
            raise ValueError(f"{arm.value} cannot reach {target} from both directions")
        poses[target] = pose
        run_ups[target] = run_up

    visits: list[Visit] = []
    for round_index in range(rounds):
        approach = APPROACHES[round_index % 2]
        sign = -1.0 if approach == "up" else 1.0
        for target in targets:
            pose = poses[target]
            start = [
                min(high, max(low, angle + sign * run_ups[target]))
                for angle, (low, high) in zip(_angles(pose), limits, strict=True)
            ]
            visits.append(Visit(target, approach, JointPose(*start), pose))
    return visits


def _angles(pose: JointPose) -> tuple[float, float, float]:
    return pose.shoulder_deg, pose.elbow_deg, pose.wrist_deg


def _mid_angles(cfg: ArmConfig) -> np.ndarray:
    windows = (cfg.shoulder_limits_deg, cfg.elbow_limits_deg, cfg.wrist_limits_deg)
    return np.array([(low + high) / 2.0 for low, high in windows])


def tip_error(cfg: ArmConfig, pose: JointPose, fit: JointFit) -> np.ndarray:
    """Tip displacement (mm) that a joint calibration error causes at ``pose``."""
    solver = ScaraKinematics(cfg)
    commanded = np.array(_angles(pose))
    actual = commanded + np.array(fit.offset_deg) + np.array(fit.scale) * (
        commanded - _mid_angles(cfg)
    )
    wanted_tip = solver.forward(pose)[-1]
    actual_tip = solver.forward(JointPose(*(float(v) for v in actual)))[-1]
    return np.array([actual_tip.x_mm - wanted_tip.x_mm, actual_tip.y_mm - wanted_tip.y_mm])


def fit_joints(cfg: ArmConfig, readings: list[Reading]) -> JointFit:
    """Regularised Gauss-Newton fit of per-joint offset and scale."""
    sigma = np.array([_OFFSET_SIGMA_DEG] * 3 + [_SCALE_SIGMA] * 3)
    measured = np.array([[r.dx_mm, r.dy_mm] for r in readings]).ravel()

    def predict(unit: np.ndarray) -> np.ndarray:
        fit = _unpack(unit * sigma)
        return np.concatenate([tip_error(cfg, r.pose, fit) for r in readings])

    params = np.zeros(6)
    step = 1e-4
    for _ in range(8):
        base = predict(params)
        jacobian = np.column_stack(
            [(predict(params + step * axis) - base) / step for axis in np.eye(6)]
        )
        rows = np.vstack([jacobian / _READING_SIGMA_MM, np.eye(6)])
        target = np.concatenate([(measured - base) / _READING_SIGMA_MM, -params])
        params = params + np.linalg.lstsq(rows, target, rcond=None)[0]
    return _unpack(params * sigma)


def _unpack(params: np.ndarray) -> JointFit:
    values = [float(v) for v in params]
    return JointFit((values[0], values[1], values[2]), (values[3], values[4], values[5]))


def analyse(
    config: RobotConfig, arm: ArmId, readings: list[Reading], puck_mm: float | None = None
) -> PrecisionReport:
    if puck_mm is None:
        puck_mm = PuckModel().puck_diameter_mm
    groups: dict[str, list[Reading]] = {}
    for reading in readings:
        groups.setdefault(reading.target, []).append(reading)
    repeated = {name: group for name, group in groups.items() if len(group) >= 2}
    if not repeated:
        raise ValueError("need at least two readings on one target to measure repeatability")

    deviations: list[float] = []
    play: list[float] = []
    for group in repeated.values():
        points = np.array([[r.dx_mm, r.dy_mm] for r in group])
        # n/(n-1): deviations from a mean of few readings understate the spread.
        spread = math.sqrt(len(group) / (len(group) - 1))
        deviations.extend(np.linalg.norm(points - points.mean(axis=0), axis=1) * spread)
        by_side = [
            np.array([[r.dx_mm, r.dy_mm] for r in group if r.approach == side])
            for side in APPROACHES
        ]
        if all(len(side) for side in by_side):
            play.append(float(np.linalg.norm(by_side[0].mean(axis=0) - by_side[1].mean(axis=0))))
    scatter = float(np.percentile(deviations, 95))
    total = float(np.percentile([math.hypot(r.dx_mm, r.dy_mm) for r in readings], 95))

    # Six unknowns, two equations per target: below four targets the fit would
    # just memorise the readings.
    fit = None
    calibrated = None
    if len(groups) >= 4:
        cfg = config.arm(arm)
        fit = fit_joints(cfg, readings)
        residuals = [
            float(np.linalg.norm(np.array([r.dx_mm, r.dy_mm]) - tip_error(cfg, r.pose, fit)))
            for r in readings
        ]
        calibrated = float(np.percentile(residuals, 95))

    best = scatter if calibrated is None else max(scatter, calibrated)
    return PrecisionReport(
        readings=len(readings),
        targets=len(groups),
        total_p95_mm=total,
        scatter_p95_mm=scatter,
        play_mm=float(np.mean(play)) if play else 0.0,
        calibrated_p95_mm=calibrated,
        tight_gap_mm=tight_gap_mm(config, puck_mm),
        # The moving puck and the parked one can both be off, towards each other.
        max_puck_mm=config.square_size_mm / math.sqrt(2.0) - 2.0 * best,
        puck_mm=puck_mm,
        fit=fit,
    )


def format_report(report: PrecisionReport) -> str:
    lines = [
        f"{report.readings} readings on {report.targets} targets "
        "(19 out of 20 visits land within the distances below)",
        f"  Miss as measured now:         {report.total_p95_mm:5.1f} mm",
        f"  Scatter between visits:       {report.scatter_p95_mm:5.1f} mm  "
        "(software cannot remove this)",
        f"  Shift with turning direction: {report.play_mm:5.1f} mm  (gear play, part of the scatter)",
    ]
    if report.calibrated_p95_mm is not None:
        lines.append(
            f"  Expected after calibration:   {report.calibrated_p95_mm:5.1f} mm"
        )
    lines.append(
        f"  Tightest gap on the board:    {report.tight_gap_mm:5.1f} mm  "
        f"with {report.puck_mm:.0f} mm pucks"
    )
    best = max(report.scatter_p95_mm, report.calibrated_p95_mm or 0.0)
    lines.append("")
    if 2.0 * report.total_p95_mm <= report.tight_gap_mm:
        lines.append("RESULT: precise enough as it is.")
    elif 2.0 * best <= report.tight_gap_mm:
        lines.append("RESULT: precise enough once calibrated. Apply the values below and re-test.")
    elif best <= report.tight_gap_mm:
        lines.append(
            "RESULT: borderline. It only fits if the magnets under the squares pull each puck "
            f"back to the centre.\nPucks of {report.max_puck_mm:.0f} mm or less would fit without that."
        )
    elif report.max_puck_mm >= 15.0:
        lines.append(
            "RESULT: not precise enough for these pucks. "
            f"Use pucks of {report.max_puck_mm:.0f} mm or less, or more precise servos."
        )
    else:
        lines.append(
            "RESULT: not precise enough for any practical puck size. "
            "Change the servos before building the second arm."
        )
    if report.calibrated_p95_mm is None:
        lines.append("Measure at least four targets to get a calibration.")
    return "\n".join(lines)


_CAL_ROW = re.compile(
    r"\{\s*(-?\d+)\s*,\s*(-?[\d.]+)f?\s*,\s*(-?[\d.]+)f?\s*,\s*([+-]?1)\s*,\s*(\d+)\s*,\s*(\d+)\s*\}"
)


def corrected_joint_cal(sketch: str, fit: JointFit) -> str:
    """Return the ``jointCal`` table from the sketch with the fit applied."""
    start = sketch.find("jointCal[3] = {")
    rows = _CAL_ROW.findall(sketch[start : sketch.find("};", start)]) if start >= 0 else []
    if len(rows) != 3:
        raise ValueError("could not find the jointCal table in the arm sketch")
    lines = ["static JointCal jointCal[3] = {"]
    for row, offset, scale in zip(rows, fit.offset_deg, fit.scale, strict=True):
        mid_us, mid_deg, us_per_deg = int(row[0]), row[1], float(row[2])
        direction, low, high = int(row[3]), row[4], row[5]
        # Command c so that c + offset + scale * (c - mid) equals the wanted angle.
        new_slope = us_per_deg / (1.0 + scale)
        new_mid = mid_us - direction * new_slope * offset
        lines.append(
            f"  {{{round(new_mid)}, {mid_deg}f, {new_slope:.3f}f, {direction:+d}, {low}, {high}}},"
        )
    lines.append("};")
    return "\n".join(lines)


def format_calibration(arm: ArmId, fit: JointFit, sketch_path: Path = FIRMWARE_SKETCH) -> str:
    lines = [f"Calibration for the {arm.value} arm:"]
    for name, offset, scale in zip(JOINTS, fit.offset_deg, fit.scale, strict=True):
        lines.append(f"  {name:<8} sits {offset:+.1f} deg off and turns {100 * scale:+.1f}% compared with the command")
    if max(abs(value) for value in fit.offset_deg) > 5.0:
        lines.append(
            "A joint is more than 5 deg off. If its horn can sit closer on the spline, re-seat it\n"
            "and re-test first, because correcting this in software uses up joint travel."
        )
    try:
        table = corrected_joint_cal(sketch_path.read_text(encoding="utf-8"), fit)
    except (OSError, ValueError) as exc:
        lines.append(f"No firmware table written: {exc}")
        return "\n".join(lines)
    lines += [
        "",
        f"Replace the jointCal table in {sketch_path.name} with this, then flash only this arm.",
        "It assumes the arm was flashed with the table that is in the sketch now.",
        "",
        table,
    ]
    return "\n".join(lines)


def save_readings(path: Path, arm: ArmId, readings: list[Reading]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"arm": arm.value, "readings": [asdict(reading) for reading in readings]}
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def load_readings(path: Path) -> tuple[ArmId, list[Reading]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    readings = [Reading(**{**row, "pose": JointPose(**row["pose"])}) for row in data["readings"]]
    return ArmId(data["arm"]), readings


def write_target_sheet(path: Path, targets: tuple[str, ...]) -> None:
    """Write an A4 PDF at true size with one millimetre-ruled target per square."""
    mm = 72.0 / 25.4
    half = 35
    pages: list[str] = []
    for first in range(0, len(targets), 6):
        ops: list[str] = []

        def line(x0: float, y0: float, x1: float, y1: float, width: float, gray: float) -> None:
            ops.append(
                f"{gray} G {width} w {x0 * mm:.3f} {y0 * mm:.3f} m {x1 * mm:.3f} {y1 * mm:.3f} l S"
            )

        def text(x: float, y: float, size: int, value: str) -> None:
            ops.append(f"BT /F1 {size} Tf {x * mm:.2f} {y * mm:.2f} Td ({value}) Tj ET")

        for slot, name in enumerate(targets[first : first + 6]):
            cx = 60.0 + 90.0 * (slot % 2)
            cy = 242.0 - 84.0 * (slot // 2)
            for i in range(-half, half + 1):
                major = i % 10 == 0
                width, gray = (0.5, 0.45) if major else (0.15, 0.8)
                line(cx + i, cy - half, cx + i, cy + half, width, gray)
                line(cx - half, cy + i, cx + half, cy + i, width, gray)
                if major and i:
                    text(cx + i - 2, cy - 3, 6, f"{i:+d}")
                    text(cx + 0.7, cy + i + 0.5, 6, f"{i:+d}")
            line(cx - half, cy, cx + half, cy, 1.0, 0.0)
            line(cx, cy - half, cx, cy + half, 1.0, 0.0)
            text(cx - half, cy + half + 1.5, 11, f"{name}   +y towards Black, +x towards file h")
        line(55, 18, 155, 18, 1.0, 0.0)
        for i in range(0, 101, 10):
            line(55 + i, 18, 55 + i, 21, 0.7, 0.0)
        text(55, 12, 9, "Print at 100% / actual size. This line must measure exactly 100 mm.")
        pages.append("\n".join(ops))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_pdf(pages, 210 * mm, 297 * mm))


def _pdf(pages: list[str], width: float, height: float) -> bytes:
    kids = " ".join(f"{4 + 2 * index} 0 R" for index in range(len(pages)))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R /ViewerPreferences << /PrintScaling /None >> >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for index, content in enumerate(pages):
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width:.2f} {height:.2f}] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * index} 0 R >>"
        )
        objects.append(f"<< /Length {len(content)} >>\nstream\n{content}\nendstream")
    body = "%PDF-1.4\n"
    offsets = []
    for number, value in enumerate(objects, start=1):
        offsets.append(len(body))
        body += f"{number} 0 obj\n{value}\nendobj\n"
    xref = len(body)
    body += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    body += "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    body += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return body.encode("ascii")

