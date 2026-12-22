from __future__ import annotations

import argparse
import dataclasses
import re
from pathlib import Path

import chess

from .config import ArmId, RobotConfig
from .game import GameManager
from .geometry import unreachable, validate_layout
from .geometry_optimizer import optimize_geometry, write_report
from .hardware import DualArmHardware, MotionFault
from .logging_config import configure_logging
from .players import (
    DEFAULT_BLACK_ELO,
    DEFAULT_BLACK_SKILL,
    DEFAULT_MOVE_TIME_S,
    DEFAULT_WHITE_ELO,
    DEFAULT_WHITE_SKILL,
    EngineProfile,
    EngineUnavailable,
)
from .precision import (
    DEFAULT_TARGETS,
    Reading,
    analyse,
    format_calibration,
    format_report,
    load_readings,
    plan_visits,
    save_readings,
    write_target_sheet,
)
from .preflight import occupancy_picture, run_checks, signal_margin
from .trajectory import TrajectoryPlanningError
from .vision import BoardVision, VisionError
from .visual_simulator import run_visual_simulator


GAME_STATE_PATH = Path("runtime_data/game_state.json")
PGN_PATH = Path("runtime_data/games.pgn")


def confirm_at_rest(arm: ArmId) -> bool:
    """Ask the person at the table whether an unpowered arm is at its rest pose."""
    print(
        f"{arm.value}: servo power is off, so the arm's position is unknown.\n"
        "  Place it by hand in the rest pose: the first two links in one straight line\n"
        "  along the outside of the long table edge, the last link bent 90 degrees\n"
        "  around the short edge. Then take your hands away.\n"
        "  If it is not in that pose, it will jump there at full speed."
    )
    try:
        return input(f"  Is the {arm.value} arm at rest? Type yes to power it: ").strip().lower() == "yes"
    except EOFError:
        return False


def reachability_command(_args: argparse.Namespace) -> int:
    report = validate_layout(RobotConfig.from_env())
    failures = list(unreachable(report))
    minimum_margin = min(
        result.singularity_margin
        for locations in report.values()
        for result in locations.values()
        if result.reachable
    )
    print(f"Checked {sum(len(locations) for locations in report.values())} required arm locations.")
    print(f"Minimum singularity margin: {minimum_margin:.3f}")
    if failures:
        for arm, name, result in failures:
            print(f"FAIL {arm.value} {name}: {result.reason}")
        return 1
    print("PASS: every board, dead-piece slot, buffer, and park location is reachable.")
    return 0


def vision_from_args(args: argparse.Namespace, mock: bool) -> BoardVision:
    vision = BoardVision(
        camera_index=getattr(args, "camera", 0),
        use_mock=mock,
        region=getattr(args, "vision_region", "board"),
    )
    calibration = getattr(args, "calibration", None)
    if calibration and not mock:
        try:
            vision.load_calibration(calibration)
        except Exception:
            vision.release()
            raise
    return vision


def manager_from_args(args: argparse.Namespace, mock: bool) -> GameManager:
    config = RobotConfig.from_env()
    if getattr(args, "port", None):
        config = dataclasses.replace(config, serial_port=args.port)
    vision = vision_from_args(args, mock)
    try:
        return GameManager(
            config=config,
            vision=vision,
            use_mock_hardware=mock,
            use_random_players=getattr(args, "random", False),
            engine_path=getattr(args, "engine", None),
            profiles=(
                EngineProfile("Stockfish White", args.white_elo, args.white_skill, args.move_time),
                EngineProfile("Stockfish Black", args.black_elo, args.black_skill, args.move_time),
            ),
            seed=getattr(args, "seed", None),
            allow_force_path=getattr(args, "force_path", False),
            state_path=None if mock else GAME_STATE_PATH,
            pgn_path=Path(args.pgn) if args.pgn else None,
            confirm_at_rest=confirm_at_rest,
        )
    except Exception:
        vision.release()
        raise


def simulate_command(args: argparse.Namespace) -> int:
    manager = manager_from_args(args, mock=True)
    manager.initialize()
    try:
        for game_index in range(args.games):
            manager.play_game(vary_opening=not args.no_openings, max_plies=args.max_plies)
            skips = manager.total_blocked_skips
            skip_note = f", skipped {skips} blocked XY move(s)" if skips else ""
            print(
                f"Simulation game {game_index + 1}: {manager.game_end} "
                f"({manager.board.ply()} plies{skip_note})"
            )
            try:
                manager.reset_board()
            except (MotionFault, RuntimeError) as exc:
                print(f"Reset after game {game_index + 1} failed: {exc}")
                return 1
            manager.game_number += 1
            manager.faulted = False
            manager.last_fault = ""
    finally:
        manager.close()
    return 0


def _wants_to_continue() -> bool:
    try:
        answer = input("Press Enter when that is done to continue, or type q to quit: ")
    except (EOFError, KeyboardInterrupt):
        return False
    return answer.strip().lower() not in {"q", "quit", "n", "no"}


def run_command(args: argparse.Namespace) -> int:
    """Play on the real robot. A fault stops the arms; the operator fixes it and goes on.

    Continuing builds everything anew (serial port, camera, engines) from the saved
    position, so it also recovers from an unplugged cable.
    """
    resume = args.resume
    games_left = args.games
    while True:
        manager = None
        try:
            manager = manager_from_args(args, mock=False)
            manager.run_endless(pause_s=args.pause, resume=resume, games=games_left)
            if not manager.interrupted:
                return 0
            print("\nStopped by you.\n")
        except (MotionFault, TrajectoryPlanningError, VisionError, RuntimeError, OSError) as exc:
            print(f"\nSTOPPED: {exc}\n")
            if manager is None:
                # Nothing was opened. Mid-game, let the operator plug things back in.
                if resume and _wants_to_continue():
                    continue
                return 1
        if games_left is not None:
            games_left -= manager.games_finished
        if manager.table_confirmed:
            resume = True
            task = "resetting the board" if manager.resetting else "playing"
            print(f"The robot was {task}. Put the pieces back like this:\n")
        else:
            print("No piece was moved. The expected position is:\n")
        print(manager.describe_position())
        print()
        if manager.interrupted:
            if manager.table_confirmed:
                print("Continue later with `run --resume`.")
            return 0
        if not _wants_to_continue():
            if manager.table_confirmed:
                print("Continue later with `run --resume`.")
            return 1


def check_command(args: argparse.Namespace) -> int:
    config = RobotConfig.from_env()
    if args.port:
        config = dataclasses.replace(config, serial_port=args.port)
    checks = run_checks(
        config,
        engine=args.engine,
        random_moves=args.random,
        open_vision=lambda: vision_from_args(args, args.mock),
        open_hardware=lambda: DualArmHardware(config, use_mock=args.mock),
        state_path=GAME_STATE_PATH,
    )
    for check in checks:
        print(f"{'OK  ' if check.ok else 'FAIL'}  {check.name}: {check.detail}")
    failed = sum(not check.ok for check in checks)
    print("\nReady to play." if not failed else f"\n{failed} problem(s) to fix before playing.")
    return 1 if failed else 0


def camera_check_command(args: argparse.Namespace) -> int:
    vision = vision_from_args(args, mock=False)
    try:
        expected = set() if args.empty else {chess.square_name(s) for s in chess.Board().piece_map()}
        print("What the camera sees (# piece, . empty, ! missing, + unexpected):\n")
        print(occupancy_picture(vision, expected))
        if args.image:
            Path(args.image).parent.mkdir(parents=True, exist_ok=True)
            vision.save_view(args.image)
            print(f"\nSaved the straightened camera picture to {args.image}")
        weakest, strongest = signal_margin(vision, expected)
        limit = vision.difference_threshold
        print(
            f"\nWeakest piece {weakest:.0f}, strongest empty square {strongest:.0f}; "
            f"a piece counts from {limit:.0f}."
        )
        if weakest < limit or strongest >= limit:
            print("FAIL: fix the squares marked ! or +.")
            return 1
        if weakest < 1.5 * limit or strongest > limit / 1.5:
            print("OK, but close to the limit. More even light would make it safer.")
        else:
            print("OK")
        return 0
    finally:
        vision.release()


def _arms_from_arg(value: str) -> list[ArmId]:
    if value == "both":
        return [ArmId.WHITE, ArmId.BLACK]
    return [ArmId(value.upper())]


def hardware_from_args(args: argparse.Namespace) -> DualArmHardware:
    """Build a bare hardware controller (no vision/engine) for bring-up commands."""
    config = RobotConfig.from_env()
    if getattr(args, "port", None):
        config = dataclasses.replace(config, serial_port=args.port)
    installed = tuple(_arms_from_arg(args.arm)) if getattr(args, "single_arm", False) else tuple(ArmId)
    return DualArmHardware(
        config=config,
        use_mock=getattr(args, "mock", False),
        confirm_at_rest=confirm_at_rest,
        installed_arms=installed,
    )


def home_command(args: argparse.Namespace) -> int:
    hardware = hardware_from_args(args)
    try:
        for arm in _arms_from_arg(args.arm):
            hardware.home(arm)
            hardware.park(arm)
            print(f"{arm.value}: homed and parked")
    finally:
        hardware.close()
    return 0


def park_command(args: argparse.Namespace) -> int:
    hardware = hardware_from_args(args)
    try:
        for arm in _arms_from_arg(args.arm):
            hardware.park(arm)
            print(f"{arm.value}: parked")
    finally:
        hardware.close()
    return 0


def status_command(args: argparse.Namespace) -> int:
    hardware = hardware_from_args(args)
    all_ok = True
    try:
        for arm in _arms_from_arg(args.arm):
            try:
                response = hardware.status(arm)
                pickup = response.telemetry.get("pickup")
                extra = f"  pickup={pickup}" if pickup is not None else ""
                detail = f"  {response.detail}" if response.detail else ""
                print(f"{arm.value}: {response.status.value}{extra}{detail}")
            except MotionFault as exc:
                all_ok = False
                label = "NO RESPONSE" if "timeout" in str(exc) else "FAULT"
                print(f"{arm.value}: {label} ({exc})")
    finally:
        hardware.close()
    return 0 if all_ok else 1


def jog_command(args: argparse.Namespace) -> int:
    hardware = hardware_from_args(args)
    arm = _arms_from_arg(args.arm)[0]
    try:
        pose = hardware.jog_joint(arm, args.joint, args.deg)
        print(
            f"{arm.value}: {args.joint} {args.deg:+.1f}° -> "
            f"shoulder {pose.shoulder_deg:.1f}°, elbow {pose.elbow_deg:.1f}°, "
            f"wrist {pose.wrist_deg:.1f}°"
        )
    except (MotionFault, ValueError) as exc:
        print(f"{arm.value}: jog refused ({exc})")
        return 1
    finally:
        hardware.close()
    return 0


def magnet_command(args: argparse.Namespace) -> int:
    hardware = hardware_from_args(args)
    on = args.state == "on"
    try:
        for arm in _arms_from_arg(args.arm):
            response = hardware.set_magnet(arm, on=on)
            print(f"{arm.value}: magnet {'ON' if on else 'OFF'} ({response.status.value})")
    finally:
        hardware.close()
    return 0


def transfer_command(args: argparse.Namespace) -> int:
    hardware = hardware_from_args(args)
    arm = _arms_from_arg(args.arm)[0]
    try:
        hardware.transfer(arm, args.source, args.destination)
        print(f"{arm.value}: transferred {args.source} -> {args.destination}")
    except MotionFault as exc:
        print(f"{arm.value}: transfer faulted ({exc})")
        return 1
    finally:
        hardware.close()
    return 0


def _ask_reading(prompt: str) -> tuple[float, float] | str:
    """Read ``x y`` in millimetres, or the single letters ``s`` (skip) / ``q`` (finish)."""
    while True:
        try:
            answer = input(prompt).strip().lower()
        except EOFError:
            return "q"
        if answer in {"s", "q"}:
            return answer
        # Commas may be decimal commas or separators, so only accept them when unambiguous.
        parts = answer.split()
        if len(parts) == 2:
            parts = [part.replace(",", ".") for part in parts]
            if all(re.fullmatch(r"[+-]?\d+(\.\d+)?", part) for part in parts):
                return float(parts[0]), float(parts[1])
        print("  Type two numbers separated by a space, such as: 1.5 -2")


def _print_precision(arm: ArmId, readings: list[Reading], puck_mm: float | None) -> int:
    try:
        report = analyse(RobotConfig.from_env(), arm, readings, puck_mm)
    except ValueError as exc:
        print(f"No result: {exc}")
        return 1
    print("\n" + format_report(report))
    # Below a millimetre the fit chases reading errors, not the servos.
    gain_mm = report.total_p95_mm - (report.calibrated_p95_mm or report.total_p95_mm)
    if report.fit is not None and gain_mm >= 1.0:
        print("\n" + format_calibration(arm, report.fit))
    return 0


def precision_command(args: argparse.Namespace) -> int:
    if args.analyse:
        arm, readings = load_readings(Path(args.analyse))
        return _print_precision(arm, readings, args.puck_mm)
    targets = tuple(args.targets)
    if args.sheet:
        write_target_sheet(Path(args.sheet), targets)
        print(f"Wrote {args.sheet}. Print it at 100% and check that the ruler line is 100 mm.")
        return 0

    arm = _arms_from_arg(args.arm)[0]
    output = Path(args.output or f"runtime_data/precision_{args.arm}.json")
    hardware = hardware_from_args(args)
    readings = []
    try:
        visits = plan_visits(hardware.config, arm, targets, args.visits)
        print(
            f"{len(visits)} stops: {len(targets)} targets, {args.visits} visits each.\n"
            "Before you start:\n"
            "  - Tape each printed target down with its cross exactly on the square's centre.\n"
            "  - Fix a pointer under the centre of the magnet, just clear of the paper.\n"
            "  - Remove all pieces and keep a hand on the emergency stop.\n"
            "At each stop, read where the pointer is: x (towards file h), then y (towards Black)."
        )
        if input("Press Enter to home the arm and start, or q to cancel: ").strip().lower() == "q":
            return 1
        hardware.home(arm)
        for number, visit in enumerate(visits, start=1):
            hardware.move_to_pose(arm, visit.approach_pose)
            hardware.move_to_pose(arm, visit.pose)
            answer = _ask_reading(
                f"[{number}/{len(visits)}] {visit.target}  x y in mm (s = skip, q = finish): "
            )
            if answer == "q":
                break
            if isinstance(answer, str):
                continue
            readings.append(Reading(visit.target, visit.approach, visit.pose, *answer))
            save_readings(output, arm, readings)
        hardware.park(arm)
    except (KeyboardInterrupt, EOFError):
        print("\nStopped early.")
    except (MotionFault, ValueError) as exc:
        print(f"\n{arm.value}: test stopped ({exc})")
    finally:
        hardware.close()
    if not readings:
        print("No readings were taken.")
        return 1
    print(f"\nReadings saved to {output}")
    return _print_precision(arm, readings, args.puck_mm)


def _positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def calibrate_command(args: argparse.Namespace) -> int:
    vision = BoardVision(
        camera_index=args.camera,
        use_mock=False,
        region=args.region,
    )
    try:
        corners: list[tuple[float, float]] = []
        if args.corners:
            vision.load_corners_json(args.corners)
            print(f"Loaded {vision.region} corners from {args.corners}")
        elif args.chessboard:
            print("Detecting 7×7 inner chessboard corners…")
            vision.calibrate_chessboard()
            print("Chessboard pattern found; outer board corners extrapolated.")
        else:
            print(
                "Click corners in this order: top-left, top-right, bottom-right, bottom-left "
                f"({vision.region} region)."
            )
            corners = vision.calibrate_interactive()
            if args.save_corners:
                vision.save_corners_json(args.save_corners, corners)
                print(f"Saved corner file to {args.save_corners}")
        input("Clear pieces from the calibrated region, then press Enter to capture the empty reference...")
        vision.capture_empty_reference()
        while True:
            input(
                "Put one piece on a1 (the corner at White's left hand) and nothing else, "
                "then press Enter..."
            )
            try:
                turned = vision.orient_to_a1()
                break
            except VisionError as exc:
                print(f"  Not yet: {exc}")
        if turned:
            print(f"The picture was turned round by {turned} degrees; corrected.")
        vision.save_calibration(args.output)
        print(f"Saved camera calibration to {args.output} (region={vision.region})")
    finally:
        vision.release()
    return 0


def visual_command(args: argparse.Namespace) -> int:
    run_visual_simulator(args)
    return 0


def optimize_geometry_command(args: argparse.Namespace) -> int:
    result = optimize_geometry(
        coarse_grid_mm=args.coarse_grid_mm,
        final_grid_mm=args.final_grid_mm,
    )
    write_report(result, Path(args.output))
    design = result.design
    evaluation = result.evaluation
    print("PASS: certified mirrored 3R arm geometry (MG995 180°)")
    print(
        f"Links: {design.link_1_mm:.0f} / {design.link_2_mm:.0f} / "
        f"{design.link_3_mm:.0f} mm (unequal OK)"
    )
    print(
        "White base: "
        f"({-design.base_x_mm:.0f}, {-design.base_setback_mm:.0f}) mm; "
        f"heading {design.forward_angle_deg:.0f} deg"
    )
    print(
        "Joint windows (180° each): "
        f"shoulder {design.shoulder_window_start_deg:.0f}.."
        f"{design.shoulder_window_start_deg + 180:.0f}, "
        f"elbow {design.elbow_window_start_deg:.0f}.."
        f"{design.elbow_window_start_deg + 180:.0f}, "
        f"wrist {design.wrist_window_start_deg:.0f}.."
        f"{design.wrist_window_start_deg + 180:.0f} deg"
    )
    print(
        f"Minimum headroom: {evaluation.min_joint_headroom_deg:.1f} deg; "
        f"minimum singularity distance: {evaluation.min_singularity_distance_deg:.1f} deg"
    )
    print(f"Report: {args.output}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Planar dual-3R chess robot controller")
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="enable debug logging on stderr",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    def add_engine_args(sub: argparse.ArgumentParser) -> None:
        sub.add_argument(
            "--engine", help="Stockfish program (default: this folder, then the system's)"
        )
        sub.add_argument(
            "--random", action="store_true", help="use random legal moves instead of Stockfish"
        )

    def add_player_args(sub: argparse.ArgumentParser) -> None:
        add_engine_args(sub)
        sub.add_argument("--white-elo", type=int, default=DEFAULT_WHITE_ELO)
        sub.add_argument("--black-elo", type=int, default=DEFAULT_BLACK_ELO)
        sub.add_argument("--white-skill", type=int, default=DEFAULT_WHITE_SKILL)
        sub.add_argument("--black-skill", type=int, default=DEFAULT_BLACK_SKILL)
        sub.add_argument(
            "--move-time",
            type=float,
            default=DEFAULT_MOVE_TIME_S,
            help="Stockfish think time per move in seconds",
        )

    reachability_parser = subparsers.add_parser("reachability", help="validate arm geometry")
    reachability_parser.set_defaults(function=reachability_command)

    optimize_parser = subparsers.add_parser(
        "optimize-geometry",
        help="search and certify the mirrored planar 3R geometry",
    )
    optimize_parser.add_argument("--output", default="runtime_data/geometry_optimization.json")
    optimize_parser.add_argument("--coarse-grid-mm", type=int, default=50)
    optimize_parser.add_argument("--final-grid-mm", type=int, default=1)
    optimize_parser.set_defaults(function=optimize_geometry_command)

    simulate_parser = subparsers.add_parser("simulate", help="run the full stack with mock hardware")
    simulate_parser.add_argument("--games", type=int, default=1)
    simulate_parser.add_argument("--max-plies", type=int)
    add_player_args(simulate_parser)
    simulate_parser.add_argument("--pgn", help="add the finished games to this PGN file")
    simulate_parser.add_argument("--seed", type=int)
    simulate_parser.add_argument("--no-openings", action="store_true")
    simulate_parser.add_argument(
        "--force-path",
        action="store_true",
        help="chess-logic only: ignore blocked XY corridors (do not use on hardware)",
    )
    simulate_parser.set_defaults(function=simulate_command)

    visual_parser = subparsers.add_parser("visual", help="open the animated dual-3R visual simulator")
    visual_parser.add_argument("--seed", type=int)
    visual_parser.add_argument("--max-plies", type=int)
    visual_parser.add_argument("--speed", type=float, default=1.0)
    visual_parser.add_argument("--paused", action="store_true")
    visual_parser.add_argument("--fps", type=int, default=60)
    add_player_args(visual_parser)
    visual_parser.add_argument(
        "--fullscreen",
        action="store_true",
        help="start in exclusive fullscreen (default is a resizable window)",
    )
    visual_parser.add_argument(
        "--width",
        type=int,
        default=1280,
        help="window width in pixels when not fullscreen (default 1280)",
    )
    visual_parser.add_argument(
        "--height",
        type=int,
        default=800,
        help="window height in pixels when not fullscreen (default 800)",
    )
    visual_parser.add_argument(
        "--record",
        help="write a headless GIF of the twin (requires Pillow) instead of opening a window",
    )
    visual_parser.add_argument(
        "--seconds",
        type=float,
        default=12.0,
        help="simulated seconds to capture when using --record (default 12)",
    )
    visual_parser.set_defaults(function=visual_command)

    default_port = RobotConfig.from_env().serial_port

    def add_camera_args(sub: argparse.ArgumentParser) -> None:
        sub.add_argument("--camera", type=int, default=0)
        sub.add_argument("--calibration", default="runtime_data/camera_calibration.npz")
        sub.add_argument(
            "--vision-region",
            choices=["board", "table"],
            default="board",
            help="board = 8×8 only; table also checks dead racks",
        )

    run_parser = subparsers.add_parser("run", help="run unattended games on physical hardware")
    run_parser.add_argument("--port", default=default_port)
    add_camera_args(run_parser)
    add_player_args(run_parser)
    run_parser.add_argument(
        "--games", type=_positive_int, help="stop after this many games (default: keep playing)"
    )
    run_parser.add_argument(
        "--pgn", default=str(PGN_PATH), help="add every finished game to this PGN file"
    )
    run_parser.add_argument("--pause", type=float, default=2.0)
    run_parser.add_argument("--seed", type=int)
    run_parser.add_argument(
        "--resume",
        action="store_true",
        help="continue the game that was interrupted (put the pieces back first)",
    )
    run_parser.set_defaults(function=run_command)

    check_parser = subparsers.add_parser(
        "check", help="check engine, camera, gateway and both arms before a game"
    )
    check_parser.add_argument("--port", default=default_port)
    add_camera_args(check_parser)
    add_engine_args(check_parser)
    check_parser.add_argument("--mock", action="store_true", help="skip the real camera and arms")
    check_parser.set_defaults(function=check_command)

    camera_check_parser = subparsers.add_parser(
        "camera-check", help="show which squares the camera sees as occupied"
    )
    add_camera_args(camera_check_parser)
    camera_check_parser.add_argument(
        "--empty", action="store_true", help="expect an empty board, not the starting position"
    )
    camera_check_parser.add_argument("--image", help="save the straightened camera picture here")
    camera_check_parser.set_defaults(function=camera_check_command)

    calibrate_parser = subparsers.add_parser("calibrate-camera", help="create camera calibration")
    calibrate_parser.add_argument("--camera", type=int, default=0)
    calibrate_parser.add_argument("--output", default="runtime_data/camera_calibration.npz")
    calibrate_parser.add_argument(
        "--region",
        choices=["board", "table"],
        default="board",
        help="board = 8×8 play area; table = full 640×400 mm including racks",
    )
    calibrate_parser.add_argument(
        "--corners",
        help="JSON file with {region, corners: [[x,y]×4]} instead of clicking",
    )
    calibrate_parser.add_argument(
        "--save-corners",
        help="write clicked corners to this JSON file for reuse",
    )
    calibrate_parser.add_argument(
        "--chessboard",
        action="store_true",
        help="auto-detect 7×7 inner corners of the 8×8 board (no mouse clicks)",
    )
    calibrate_parser.set_defaults(function=calibrate_command)

    # —— Supervised hardware bring-up commands ——
    def add_single_arm_arg(sub: argparse.ArgumentParser) -> None:
        sub.add_argument(
            "--single-arm",
            action="store_true",
            help="the other arm is not built yet: do not try to park it",
        )

    def add_hardware_args(sub: argparse.ArgumentParser, *, arm_default: str = "both") -> None:
        sub.add_argument("--port", default=default_port, help="gateway serial port")
        sub.add_argument(
            "--mock",
            action="store_true",
            help="use the mock transport (dry-run the command with no hardware)",
        )
        sub.add_argument(
            "--arm",
            choices=["white", "black", "both"],
            default=arm_default,
            help=f"which arm(s) to target (default: {arm_default})",
        )

    status_parser = subparsers.add_parser(
        "status", help="ping the gateway and arm ESP32s (connectivity check)"
    )
    add_hardware_args(status_parser)
    status_parser.set_defaults(function=status_command)

    home_parser = subparsers.add_parser("home", help="home then park one or both arms")
    add_hardware_args(home_parser)
    home_parser.set_defaults(function=home_command)

    park_parser = subparsers.add_parser("park", help="park one or both arms in the outside L-rest")
    add_hardware_args(park_parser)
    park_parser.set_defaults(function=park_command)

    jog_parser = subparsers.add_parser("jog", help="nudge a single joint (supervised)")
    add_hardware_args(jog_parser, arm_default="white")
    jog_parser.add_argument("--joint", choices=["shoulder", "elbow", "wrist"], required=True)
    jog_parser.add_argument("--deg", type=float, required=True, help="signed angle delta in degrees")
    add_single_arm_arg(jog_parser)
    jog_parser.set_defaults(function=jog_command)

    magnet_parser = subparsers.add_parser("magnet", help="toggle the electromagnet (supervised)")
    add_hardware_args(magnet_parser, arm_default="white")
    magnet_parser.add_argument("--state", choices=["on", "off"], required=True)
    magnet_parser.set_defaults(function=magnet_command)

    transfer_parser = subparsers.add_parser(
        "transfer", help="run one supervised straight-line piece transfer"
    )
    add_hardware_args(transfer_parser, arm_default="white")
    transfer_parser.add_argument(
        "--from", dest="source", required=True, help="source location, e.g. board:e2 or dead:WHITE:0"
    )
    transfer_parser.add_argument(
        "--to", dest="destination", required=True, help="destination location, e.g. board:e4"
    )
    add_single_arm_arg(transfer_parser)
    transfer_parser.set_defaults(function=transfer_command)

    precision_parser = subparsers.add_parser(
        "precision-test", help="measure how precisely one arm places its magnet"
    )
    precision_parser.add_argument("--port", default=default_port, help="gateway serial port")
    precision_parser.add_argument(
        "--mock", action="store_true", help="practise the test with no hardware"
    )
    precision_parser.add_argument("--arm", choices=["white", "black"], default="white")
    add_single_arm_arg(precision_parser)
    precision_parser.add_argument(
        "--visits", type=_positive_int, default=6, help="visits per target (default 6)"
    )
    precision_parser.add_argument(
        "--targets",
        nargs="+",
        choices=chess.SQUARE_NAMES,
        metavar="SQUARE",
        default=list(DEFAULT_TARGETS),
        help=f"squares to measure (default: {' '.join(DEFAULT_TARGETS)})",
    )
    precision_parser.add_argument("--puck-mm", type=float, help="puck diameter (default 30)")
    precision_parser.add_argument("--output", help="where to save the readings (JSON)")
    precision_parser.add_argument(
        "--sheet", metavar="PDF", help="only write the printable targets to this PDF"
    )
    precision_parser.add_argument(
        "--analyse", metavar="JSON", help="only re-analyse readings saved earlier"
    )
    precision_parser.set_defaults(function=precision_command)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    configure_logging(verbose=getattr(args, "verbose", False))
    try:
        return args.function(args)
    except (MotionFault, EngineUnavailable, VisionError, OSError) as exc:
        # OSError includes a serial port that is missing or already in use.
        print(f"Stopped: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
