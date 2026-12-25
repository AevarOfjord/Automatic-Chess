"""Command line of the lifting robot: ``python -m lifting_robot --help``."""

from __future__ import annotations

import argparse
import math
import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from chess_robot.logging_config import configure_logging
from chess_robot.players import (
    DEFAULT_ENGINE_ELO, DEFAULT_ENGINE_SKILL, EngineProfile, EngineUnavailable, Player, RandomPlayer, StockfishPlayer,
)

from . import calibration as cal
from .bus import BIG, SMALL, BusError, Family, ServoBus, connect, detect_family, open_serial, usb_ports
from .calibration import FAMILY, SERVO_IDS, SQUARES, ArmCalibration, CalibrationError
from .game import Game
from .geometry import JOINTS, Side, all_places, place_point, reaches
from .panel import BLINK, BUTTONS, LABELS, ON, Buttons, Panel, PanelLost, find_panel
from .robot import Fault, NotReady, RealClock, Robot, Settings
from .simulation import SimClock, Table, true_calibration

DATA = Path("runtime_data")
CALIBRATION = DATA / "lifting_calibration.json"
SAVED_GAME = DATA / "lifting_game.json"
GAMES = DATA / "lifting_games.pgn"

Ask = Callable[[str], str]


class Stopped(RuntimeError):
    """The person did not want to go on."""


def ask(question: str) -> str:
    try:
        return input(question).strip().lower()
    except EOFError:
        return ""


def confirm(question: str, asker: Ask, word: str = "go") -> None:
    if asker(f"{question}\nType {word} to continue, or anything else to stop: ") != word:
        raise Stopped("stopped; nothing moved")


def devices(args: argparse.Namespace) -> list[str]:
    found = args.port or usb_ports()
    if not found:
        raise BusError("no USB servo adapter found. Is it plugged in, with its jumper on B?")
    return found


# ---------------------------------------------------------------- one servo on the bench


def only_servo(args: argparse.Namespace) -> tuple[ServoBus, int]:
    """The one servo that is connected. Two would make it unclear which one is meant."""
    hits = []
    for device in devices(args):
        port = open_serial(device)
        hit = detect_family(port)
        if hit is None:
            port.close()
            continue
        bus = ServoBus(port, hit[0], device)
        hits += [(bus, servo) for servo in bus.scan()]
    if not hits:
        raise BusError("no servo answers. Is it plugged in, and does the adapter have power?")
    if len(hits) > 1:
        raise BusError(f"{len(hits)} servos answer. Connect only one for this")
    return hits[0]


def report(bus: ServoBus, servo: int) -> bool:
    family, reading = bus.family, bus.reading(servo)
    angle = reading.position * family.deg_per_count
    print(
        f"{family.name} number {servo} on {bus.name}: {angle:.1f} degrees (count {reading.position}), "
        f"{reading.volts:.1f} V, {reading.celsius} C"
    )
    ok = True
    if not family.min_volts <= reading.volts <= family.max_volts:
        print(f"  WRONG VOLTAGE: it needs {family.min_volts} to {family.max_volts} V. Unplug the power.")
        ok = False
    if problems := reading.problems():
        print(f"  It reports: {', '.join(problems)}")
        ok = False
    return ok


def servo_command(args: argparse.Namespace, asker: Ask = ask) -> int:
    if args.action == "list":
        count = 0
        for device in devices(args):
            port = open_serial(device)
            try:
                hit = detect_family(port)
                if hit:
                    bus = ServoBus(port, hit[0], device)
                    for servo in bus.scan():
                        report(bus, servo)
                        count += 1
            finally:
                port.close()
        print(f"{count} servos found.")
        return 0 if count else 1
    bus, servo = only_servo(args)
    try:
        return bench(bus, servo, args.action, args.number, asker)
    finally:
        bus.close()


def bench(bus: ServoBus, servo: int, action: str, number: int | None, asker: Ask, clock=None) -> int:
    clock = clock or RealClock()
    if not report(bus, servo):
        return 1
    if action == "number":
        if number is None or not 1 <= number <= 4:
            raise ValueError("say which number to give it, 1 to 4")
        bus.change_id(servo, number)
        if not bus.ping(number):
            raise BusError(f"the servo does not answer as number {number}")
        print(f"It is now number {number}. Put a label on it.")
        return 0
    middle = bus.family.counts // 2
    start = bus.reading(servo).position
    what = "turn to the middle of its travel" if action == "center" else "turn 15 degrees each way"
    confirm(f"The servo will {what}. Nothing may be attached to it that can hit something.", asker)
    limit = 15 / bus.family.deg_per_count
    low, high = (0, 4095) if bus.family is BIG else (20, 1003)
    start = min(max(start, low), high)
    stops = [middle] if action == "center" else [start + limit, start - limit, start]
    worst = 0.0
    at = float(start)
    if action == "center":
        bus.save_limits(servo, low, high)  # an earlier calibration may have narrowed them
    bus.set_goal(servo, start)
    bus.set_torque_limit(servo, 0.5)
    bus.set_torque(servo, True)
    try:
        for stop in stops:
            stop = min(max(stop, low), high)
            steps = max(1, math.ceil(abs(stop - at) * bus.family.deg_per_count / 1.0))
            for i in range(1, steps + 1):  # one degree at a time, 50 degrees a second
                bus.set_goal(servo, round(at + (stop - at) * i / steps))
                clock.sleep(0.02)
            clock.sleep(0.6)
            at = stop
            miss = abs(bus.reading(servo).position - stop) * bus.family.deg_per_count
            worst = max(worst, miss)
            print(f"  asked for {stop * bus.family.deg_per_count:.1f} degrees, off by {miss:.2f}")
    finally:
        if action == "test":
            bus.set_torque(servo, False)
    good = worst <= 1.0
    print("Good." if good else "It does not get where it should. Check its power, and that nothing blocks it.")
    if action == "center":
        print("It holds the middle until you switch its power off.")
    return 0 if good else 1


# ---------------------------------------------------------------- the whole robot


class Session:
    """A robot, real or simulated, with what is needed to talk to the person beside it."""

    def __init__(self, args: argparse.Namespace, sides: tuple[Side, ...], places: list[str] | None = None) -> None:
        settings = replace(Settings(), speed=args.speed)
        self.mock = args.mock
        self.table: Table | None = None
        if args.mock:
            self.table, clock = Table(sides, places), SimClock()
            clock.tables.append(self.table)
            self.robot = Robot(self.table.buses(), true_calibration(self.table), settings, clock)
            self.asker: Ask = lambda question: "go"
            return
        arms = cal.load(CALIBRATION)
        missing = [side.value for side in sides if side not in arms]
        if missing:
            raise NotReady(f"the {' and '.join(missing)} arm is not calibrated yet: run `calibrate` first")
        buses = connect(devices(args))
        # An arm that is calibrated but unplugged cannot be in the way by itself.
        if len(sides) == 1 and sides[0].other in arms and not answers(buses, sides[0].other):
            del arms[sides[0].other]
            print(f"The {sides[0].other.value} arm does not answer. Make sure it is out of the way.")
        self.robot = Robot(buses, arms, settings)
        self.asker = ask

    def start(self) -> None:
        """Asks the person, checks everything and only then powers the arms."""
        while True:
            print(
                "\nBefore the arms move:\n"
                "  1. The power switch is on and lit.\n"
                "  2. No piece is in the fingers.\n"
                "  3. Turn each arm by hand to its rest place: off the board, folded out to its owner's right.\n"
                "  4. Keep hands clear, with one hand near the power switch."
            )
            confirm("The arms will raise their heads and go to rest.", self.asker)
            try:
                self.robot.start()
                return
            except (NotReady, BusError) as exc:
                print(f"Not yet: {exc}.")

    def recover(self) -> None:
        """After a fault: let go, let the person tidy up, then start again."""
        print("\nThe arms are stopped. Take any piece out of the fingers.")
        confirm("The arms will now go limp, and the heads may sink.", self.asker)
        self.robot.relax()


def answers(buses: dict[Family, ServoBus], side: Side) -> bool:
    return any(bus.ping(SERVO_IDS[side][name]) for name in JOINTS for f, bus in buses.items() if FAMILY[name] is f)


def check_command(args: argparse.Namespace) -> int:
    arms = cal.load(CALIBRATION)
    buses = connect(devices(args))
    good = True
    try:
        for family in (BIG, SMALL):
            if family not in buses:
                print(f"No {family.name} answers.")
                good = False
        for side in Side:
            for name in JOINTS:
                family, servo = FAMILY[name], SERVO_IDS[side][name]
                if family not in buses:
                    continue
                print(f"{side.value} {name}: ", end="")
                if not buses[family].ping(servo):
                    print("no answer")
                    good = False
                    continue
                good &= report(buses[family], servo)
                if side in arms:
                    value = arms[side].joints[name].value(buses[family].reading(servo).position)
                    print(f"  = {value:.1f} {'mm' if name == 'lift' else 'degrees'}")
        for side in Side:
            print(f"{side.value} arm: {'calibrated' if side in arms else 'not calibrated'}")
            good &= side in arms
    finally:
        for bus in buses.values():
            bus.close()
    return 0 if good else 1


def calibrate_command(args: argparse.Namespace) -> int:
    side = Side(args.arm)
    buses = connect(devices(args))
    try:
        arm = calibrate(buses, side, ask, print)
        arms = cal.load(CALIBRATION)
        arms[side] = arm
        cal.save(CALIBRATION, arms)
    finally:
        for bus in buses.values():
            bus.close()
    print(f"Saved in {CALIBRATION}. Next: python -m lifting_robot reach --arm {side.value}")
    return 0


def calibrate(buses: dict[Family, ServoBus], side: Side, asker: Ask, say: Callable[[str], None], clock=None) -> ArmCalibration:
    """The person holds the limp arm over known squares; at the end only the fingers move by themselves."""
    clock = clock or RealClock()
    for name in JOINTS:
        family, servo = FAMILY[name], SERVO_IDS[side][name]
        if family not in buses or not buses[family].ping(servo):
            raise NotReady(f"the {side.value} {name} servo ({family.name} number {servo}) does not answer")
        volts = buses[family].reading(servo).volts
        if not family.min_volts <= volts <= family.max_volts:
            raise NotReady(f"the {side.value} {name} servo gets {volts:.1f} V, which is wrong for it")
        buses[family].set_torque(servo, False)

    def count(name: str) -> int:
        """Middle one of a few readings, so that one shaky one does no harm."""
        values = []
        for _ in range(9):
            values.append(buses[FAMILY[name]].reading(SERVO_IDS[side][name]).position)
            clock.sleep(0.02)
        return sorted(values)[4]

    say("The arm is limp now. You move it by hand; do it slowly, and take every piece off the board first.")
    confirm("Fold the arm so that the two links make a right angle, with the head over the middle of the board.", asker)
    for name in ("shoulder", "elbow"):
        buses[BIG].call_this_the_middle(SERVO_IDS[side][name])
    samples = {}
    for square in SQUARES[side]:
        confirm(
            f"Put one pawn on the middle of {square}. Lower the open fingers around its knob, so that the knob "
            "is centred between them. The elbow stays on the arm's right-hand side.",
            asker,
        )
        samples[square] = count("shoulder"), count("elbow")
        if square == SQUARES[side][0]:
            confirm("Same place: close the fingers under the knob, with the pawn still flat on the board.", asker)
            lift_down, grip_closed = count("lift"), count("grip")
            confirm("Open the fingers wide.", asker)
            grip_open = count("grip")
            confirm("Raise the head as far as it goes, and hold it there.", asker)
            lift_raised = count("lift")
    joints, misses = cal.fit_joints(side, samples)
    for square, miss in misses.items():
        say(f"  {square}: {miss:.1f} mm off")
    if max(misses.values()) > cal.MAX_MISS_MM:
        raise CalibrationError(
            f"the readings disagree by more than {cal.MAX_MISS_MM:.0f} mm. Try again, with the knob centred in the fingers"
        )
    joints["lift"] = cal.lift_map(lift_down, lift_raised)
    joints["grip"] = cal.grip_map(grip_closed, grip_open)
    arm = ArmCalibration(joints)
    limits = {name: arm.count_limits(name) for name in JOINTS}  # all of them, before saving any
    for name, (low, high) in limits.items():
        buses[FAMILY[name]].save_limits(SERVO_IDS[side][name], low, high)

    confirm("Now the fingers move by themselves. First with nothing between them: take the pawn away, hands clear.", asker)
    nothing = _measure_grip(buses[SMALL], side, arm, clock)
    confirm("Again, now with a pawn's knob held between the open fingers. Hold the pawn by its foot.", asker)
    knob = _measure_grip(buses[SMALL], side, arm, clock)
    arm = replace(arm, grip_on_knob=knob, grip_on_nothing=nothing)
    if arm.feels_pieces:
        say("The fingers can tell a piece from an empty grip, so a missed piece will stop the arms.")
    else:
        say(
            "The fingers stop at about the same place with and without a piece, so the robot CANNOT notice a missed "
            "or dropped piece. Watch it while it plays."
        )
    return arm


def _measure_grip(bus: ServoBus, side: Side, arm: ArmCalibration, clock) -> float:
    servo, mapping = SERVO_IDS[side]["grip"], arm.joints["grip"]
    bus.set_goal(servo, min(max(bus.reading(servo).position, 0), bus.family.counts - 1))
    bus.set_torque(servo, True)
    try:
        for angle in (24.0, -Settings().squeeze_deg):
            bus.set_goal(servo, mapping.count(angle))
            clock.sleep(1.0)
        return mapping.value(bus.reading(servo).position)
    finally:
        bus.set_goal(servo, mapping.count(24.0))
        clock.sleep(0.6)
        bus.set_torque(servo, False)


def reach_command(args: argparse.Namespace) -> int:
    side = Side(args.arm)
    session = Session(args, (side,))
    places = args.places or [*SQUARES[side], *(p for p in all_places(side) if p.startswith(side.value))][:21]
    check_places(side, places)

    def run() -> None:
        print("Take all pieces off the board and trays.")
        session.start()
        for place in places:
            session.robot.hover(side, place)
            print(f"  over {place}")
            session.robot.clock.sleep(args.pause)
        session.robot.rest()
        print("Done.")

    return supervised(session, run)


def carry_command(args: argparse.Namespace) -> int:
    side = Side(args.arm)
    check_places(side, [args.source, args.destination])
    session = Session(args, (side,), [args.source])

    def run() -> None:
        print(f"Put one piece on {args.source}, and leave {args.destination} empty.")
        session.start()
        for i in range(args.times):
            session.robot.carry(side, args.source, args.destination)
            session.robot.carry(side, args.destination, args.source)
            print(f"  {i + 1} of {args.times}: there and back")
        session.robot.rest()
        print(f"Done. Measure how far the piece stands from the middle of {args.source}; under 4 mm is needed.")

    return supervised(session, run)


def check_places(side: Side, places: list[str]) -> None:
    for place in places:
        place_point(place)
        if not reaches(side, place):
            raise ValueError(f"the {side.value} arm cannot reach {place}")


def supervised(session: Session, run: Callable[[], None]) -> int:
    """For the tests: a fault ends them, with the arms holding still."""
    robot = session.robot
    try:
        run()
        robot.relax()
        return 0
    except KeyboardInterrupt:
        robot.freeze("stopped from the keyboard")
        print("\nStopped. The arms hold still. Switch the power off before you touch them.")
        return 130
    except Fault as exc:
        print(f"\nSTOPPED: {exc}.\nSwitch the power off before you touch the arms.")
        return 1
    finally:
        robot.close()


def play_command(args: argparse.Namespace) -> int:
    players = make_players(args)
    try:
        folder = DATA / "mock" if args.mock else DATA
        probe = Game(None, players, folder / SAVED_GAME.name)  # type: ignore[arg-type]
        if args.resume:
            probe.load()
        elif probe.state_path.exists() and not args.mock:
            print("Starting a new game. The saved one is dropped; to go on with it, stop here and add --resume.")
        session = Session(args, tuple(Side), list(probe.pieces.places.values()))
        game = probe
        game.robot, game.pgn_path = session.robot, folder / GAMES.name
        panel = None if args.mock or args.keyboard else find_panel()
        if panel is None and not args.mock:
            print("Playing from the keyboard" + ("." if args.keyboard else ": no button board found."))
        return play(session, game, args, panel)
    finally:
        for player in players:
            player.close()


def play(session: Session, game: Game, args: argparse.Namespace, panel: Panel | None = None) -> int:
    robot = session.robot
    try:
        if panel:
            return Buttons(panel, robot, game).play(args.games, args.max_moves)
        while True:
            try:
                print("\nThe table has to look like this:\n\n" + game.describe())
                session.start()
                game.save()
                game.run(args.games, args.max_moves)
                robot.relax()
                return 0
            except Fault as exc:
                print(f"\nSTOPPED: {exc}.")
                if session.mock:
                    return 1
                session.recover()
    except KeyboardInterrupt:
        robot.freeze("stopped from the keyboard")
        print(
            "\nStopped. The arms hold still. Switch the power off before you touch them.\n"
            "Go on later with: python -m lifting_robot play --resume"
        )
        return 130
    except PanelLost as exc:
        robot.freeze(str(exc))
        print(
            f"\nSTOPPED: {exc}.\nThe arms hold still. Switch the power off before you touch them.\n"
            "Go on later with: python -m lifting_robot play --resume"
        )
        return 1
    finally:
        if panel:
            panel.close()
        robot.close()


def panel_command(args: argparse.Namespace) -> int:
    """Lights one button after the other, and waits for each to be pressed."""
    panel = find_panel()
    if panel is None:
        print("No button board found. Is its USB lead plugged in, and is main.py on it?")
        return 1
    try:
        for name in BUTTONS:
            panel.lights(**{name: BLINK})
            print(f"Press the blinking button. It has to be {LABELS[name]}.")
            pressed = panel.wait(*BUTTONS)
            if pressed != name:
                print(f"That was {LABELS[pressed]}. Two wires are swapped: check the lights and the buttons.")
                return 1
        panel.lights(**{name: ON for name in BUTTONS})
        print("Good. All five are lit now; press any of them to finish.")
        panel.wait(*BUTTONS)
        return 0
    except PanelLost as exc:
        print(f"{exc}")
        return 1
    finally:
        panel.close()


def make_players(args: argparse.Namespace) -> tuple[Player, Player]:
    if args.random:
        seed = args.seed
        return RandomPlayer(seed), RandomPlayer(None if seed is None else seed + 1)
    profile = EngineProfile("Stockfish", args.elo, DEFAULT_ENGINE_SKILL, args.think)
    first = StockfishPlayer(args.engine, profile)
    try:
        return first, StockfishPlayer(args.engine, profile)
    except Exception:
        first.close()
        raise


# ---------------------------------------------------------------- command line


def speed(text: str) -> float:
    value = float(text)
    if not 0.1 <= value <= 1.0:
        raise argparse.ArgumentTypeError("must be between 0.1 and 1")
    return value


def positive(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="python -m lifting_robot", description="Control software for the lifting robot")
    commands = top.add_subparsers(dest="command", required=True)

    def add(name: str, text: str, run: Callable[[argparse.Namespace], int]) -> argparse.ArgumentParser:
        sub = commands.add_parser(name, help=text, description=text)
        sub.add_argument("--port", action="append", help="USB adapter, such as COM5; give it twice for two. Default: find them")
        sub.set_defaults(run=run)
        return sub

    def moving(sub: argparse.ArgumentParser, default: float) -> None:
        sub.add_argument("--speed", type=speed, default=default, help=f"share of full speed (default {default})")
        sub.add_argument("--mock", action="store_true", help="simulated arms, no hardware")

    sub = add("servo", "find, test, center or number servos", servo_command)
    sub.add_argument("action", choices=("list", "test", "center", "number"), help="all but list need exactly one servo connected")
    sub.add_argument("number", type=int, nargs="?", help="for `number`: 1 to 4")

    add("check", "read every servo; moves nothing", check_command)

    add("panel", "try the console's buttons and lights; moves nothing", panel_command)

    sub = add("calibrate", "teach the robot where one arm's joints are", calibrate_command)
    sub.add_argument("--arm", choices=[s.value for s in Side], required=True)

    sub = add("reach", "hold one arm's fingers over places, without pieces", reach_command)
    sub.add_argument("--arm", choices=[s.value for s in Side], required=True)
    sub.add_argument("--pause", type=float, default=1.0, help="seconds over each place")
    sub.add_argument("places", nargs="*", help="such as e4 or ivory:0")
    moving(sub, 0.3)

    sub = add("carry", "carry one piece there and back", carry_command)
    sub.add_argument("--arm", choices=[s.value for s in Side], required=True)
    sub.add_argument("source")
    sub.add_argument("destination")
    sub.add_argument("--times", type=positive, default=1)
    moving(sub, 0.3)

    sub = add("play", "play chess with both arms", play_command)
    sub.add_argument("--games", type=positive, help="stop after this many (default: play on)")
    sub.add_argument("--max-moves", type=positive, help="end each game after this many single moves")
    sub.add_argument("--resume", action="store_true", help="go on with a stopped game")
    sub.add_argument("--keyboard", action="store_true", help="ask on the keyboard, not with the console's buttons")
    sub.add_argument("--random", action="store_true", help="random legal moves instead of Stockfish")
    sub.add_argument("--seed", type=int)
    sub.add_argument("--engine", help="path of the chess engine")
    sub.add_argument("--elo", type=int, default=DEFAULT_ENGINE_ELO)
    sub.add_argument("--think", type=float, default=1.0, help="seconds per move")
    moving(sub, 0.6)
    return top


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    configure_logging()
    try:
        return args.run(args)
    except (BusError, CalibrationError, NotReady, EngineUnavailable, Stopped, ValueError) as exc:
        print(f"{exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
