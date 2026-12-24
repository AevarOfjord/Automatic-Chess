"""The lifting robot's servo protocol, calibration, motion and safety stops, on simulated servos."""

import math
import re
import unittest
from pathlib import Path

from lifting_robot.__main__ import bench, calibrate
from lifting_robot.bus import BIG, SMALL, BusError, ServoBus, detect_family, packet
from lifting_robot.calibration import SQUARES, ArmCalibration, CalibrationError, JointMap, fit_joints
from lifting_robot.geometry import (
    JOINTS, LIMITS, LINK, REST, SHOULDER_Y, Side, all_places, clearance, forward, inverse, place_point, pose_for,
    reaches, swing, to_arm,
)
from lifting_robot.robot import Fault, NotReady, Robot
from lifting_robot.simulation import TRUE_MAPS, SimClock, Table, true_calibration

GEN = (Path(__file__).parent.parent / "lifting_robot/source/gen.py").read_text(encoding="utf-8")


def make(places=(), sides=tuple(Side)):
    table, clock = Table(sides, list(places)), SimClock()
    clock.tables.append(table)
    return table, Robot(table.buses(), true_calibration(table), clock=clock), clock


class GeometryTest(unittest.TestCase):
    def test_numbers_match_the_printed_design(self) -> None:
        self.assertIn(f"L, YB = {LINK:g}, {SHOULDER_Y:g}", GEN)
        for name, unit in (("shoulder", " deg"), ("elbow", " deg"), ("lift", ""), ("grip", " deg")):
            low, high = LIMITS[name]
            self.assertRegex(GEN, rf"joint {name} = .*limit: {re.escape(f'{low:g}..{high:g}{unit}')},")

    def test_places(self) -> None:
        self.assertEqual(place_point("a1"), (-122.5, -122.5))
        self.assertEqual(place_point("ivory:0"), (-206.5, -122.5))  # the spare queens' places in gen.py
        self.assertEqual(place_point("red:0"), (206.5, 122.5))
        for bad in ("i1", "a9", "e", "ivory:16", "blue:1"):
            with self.assertRaises(ValueError):
                place_point(bad)
        self.assertFalse(reaches(Side.IVORY, "red:2"))

    def test_every_place_is_within_reach(self) -> None:
        for side in Side:
            for place in all_places(side):
                tip = forward(pose_for(side, place))
                for a, b in zip(tip, to_arm(side, place_point(place))):
                    self.assertAlmostEqual(a, b, places=6)
        with self.assertRaises(ValueError):
            inverse((0, 60))  # needs the elbow past its stop

    def test_every_swing_stays_clear_of_the_resting_arm(self) -> None:
        poses = [pose_for(Side.IVORY, place) for place in all_places(Side.IVORY)] + [REST]
        worst = min(
            clearance(p, REST) for i, a in enumerate(poses) for b in poses[:i] for p in swing(a, b, 6)
        )
        self.assertGreater(worst, 15)


class BusTest(unittest.TestCase):
    def test_packets_and_byte_order(self) -> None:
        self.assertEqual(packet(1, 1), bytes.fromhex("ffff010201fb"))  # the ping from the maker's manual
        self.assertEqual(BIG.pack(2048), b"\x00\x08")
        self.assertEqual(SMALL.pack(512), b"\x02\x00")

    def test_tells_the_two_kinds_apart(self) -> None:
        table = Table()
        for family, port in table.ports.items():
            self.assertEqual(detect_family(port, range(5)), (family, 1))

    def test_a_lost_answer_is_asked_again(self) -> None:
        table = Table()
        bus = table.buses()[BIG]
        table.ports[BIG].lose = 2
        self.assertAlmostEqual(bus.reading(1).volts, 12.0)
        table.ports[BIG].lose = 3
        with self.assertRaises(BusError):
            bus.reading(1)

    def test_damaged_answer(self) -> None:
        table = Table()
        port = table.ports[SMALL]
        real = port.read
        port.read = lambda size: bytes(b ^ 4 for b in real(size))  # type: ignore[method-assign]
        with self.assertRaises(BusError):
            ServoBus(port, SMALL).reading(1)

    def test_bench_commands(self) -> None:
        for family, port in Table((Side.IVORY,)).ports.items():
            del port.servos[1]
            clock = SimClock()

            class One:
                def step(self, seconds: float, servo=port.servos[0]) -> None:
                    servo.step(seconds)

            clock.tables.append(One())  # type: ignore[arg-type]
            bus = ServoBus(port, family)
            for action in ("test", "center"):
                self.assertEqual(bench(bus, 1, action, None, lambda q: "go", clock), 0)
            self.assertEqual(bus.reading(1).position, family.counts // 2)
            self.assertEqual(bench(bus, 1, "number", 3, lambda q: "go", clock), 0)
            self.assertEqual(bus.scan(range(5)), [3])
            port.servos[0].memory[62] = 90 if family is BIG else 120
            self.assertEqual(bench(bus, 3, "test", None, lambda q: self.fail("moved at a wrong voltage"), clock), 1)


class CalibrationTest(unittest.TestCase):
    def person(self, table: Table, side: Side, wrong: str = ""):
        """Does by hand what ``calibrate`` asks for."""

        def do(question: str) -> str:
            if "right angle" in question:
                table.put_arm(side, shoulder=35, elbow=88)
                maps = table.maps[side]
                # The servo will call this place 2048, which moves the true zero with it.
                table.maps[side] = maps | {
                    name: JointMap(2048 - maps[name].per_unit * at, maps[name].per_unit)
                    for name, at in (("shoulder", 35), ("elbow", 88))
                }
            for square in SQUARES[side]:
                if f"middle of {square}." in question:
                    pose = pose_for(side, wrong if wrong and square[0] == "d" else square)
                    table.put_arm(side, shoulder=pose[0] + 0.2, elbow=pose[1] - 0.2, lift=1, grip=15)
            if "close the fingers" in question:
                table.put_arm(side, lift=0, grip=0)
            elif "Open the fingers" in question:
                table.put_arm(side, grip=20)
            elif "Raise the head" in question:
                table.put_arm(side, lift=50)
            elif "knob held" in question:
                table.put_arm(side, lift=0)
                table.pieces["pawn"] = place_point(SQUARES[side][-1])
            return "go"

        return do

    def test_calibrating_by_hand_then_moving(self) -> None:
        for side in Side:
            table, clock = Table((side,)), SimClock()
            clock.tables.append(table)
            said: list[str] = []
            arm = calibrate(table.buses(), side, self.person(table, side), said.append, clock)
            self.assertTrue(arm.feels_pieces, said)
            for name in JOINTS:
                self.assertAlmostEqual(arm.joints[name].value(table.maps[side][name].count(30)), 30, delta=0.6)
            table.pieces = {"p": place_point("e4")}
            table.held[side] = None
            table.put_arm(side, shoulder=REST[0], elbow=REST[1], lift=10, grip=3)
            robot = Robot(table.buses(), {side: arm}, clock=clock)
            robot.start()
            robot.carry(side, "e4", "c6")
            self.assertEqual(table.standing("c6"), "p")

    def test_wrong_square_is_noticed(self) -> None:
        table = Table((Side.IVORY,))
        with self.assertRaises(CalibrationError):
            calibrate(table.buses(), Side.IVORY, self.person(table, Side.IVORY, wrong="e4"), print, SimClock())
        self.assertEqual(table.servos[Side.IVORY, "shoulder"].get(11), 4095)  # nothing was saved

    def test_mirrored_readings_are_refused(self) -> None:
        samples = {}
        for square in ("a4", "h4", "d4"):  # the elbow hardly tells its direction here if held on the wrong side
            shoulder, elbow = pose_for(Side.IVORY, square)
            samples[square] = round(2000 + (shoulder + elbow) * 11.4), round(2000 + 11.4 * 60)
        with self.assertRaises(CalibrationError):
            fit_joints(Side.IVORY, samples)

    def test_lift_that_runs_out_of_travel(self) -> None:
        arm = ArmCalibration({**TRUE_MAPS[Side.IVORY], "lift": JointMap(300, TRUE_MAPS[Side.IVORY]["lift"].per_unit)})
        with self.assertRaisesRegex(CalibrationError, "gear"):
            arm.count_limits("lift")


class MotionTest(unittest.TestCase):
    def test_both_arms_carry(self) -> None:
        table, robot, _ = make(["e2", "d7", "ivory:0"])
        robot.start()
        robot.carry(Side.IVORY, "e2", "e4")
        robot.carry(Side.RED, "d7", "red:15")
        robot.carry(Side.IVORY, "ivory:0", "h8")
        robot.rest()
        self.assertEqual([table.standing(p) for p in ("e4", "red:15", "h8")], ["e2", "d7", "ivory:0"])
        self.assertGreater(table.closest, 10)

    def test_nothing_moves_before_start(self) -> None:
        table, robot, clock = make(["e2"])
        before = {k: s.position for k, s in table.servos.items()}
        with self.assertRaises(Fault):
            robot.carry(Side.IVORY, "e2", "e4")
        clock.sleep(1)
        self.assertEqual(before, {k: s.position for k, s in table.servos.items()})
        self.assertFalse(any(s.torque for s in table.servos.values()))

    def refuses(self, table: Table, robot: Robot, pattern: str) -> None:
        with self.assertRaisesRegex(NotReady, pattern):
            robot.start()
        self.assertFalse(any(s.torque for s in table.servos.values()))

    def test_start_refusals(self) -> None:
        table, robot, _ = make()
        table.put_arm(Side.RED, shoulder=30)
        self.refuses(table, robot, "red arm is not in its rest place")
        table, robot, _ = make()
        table.servos[Side.IVORY, "lift"].memory[62] = 120
        self.refuses(table, robot, "12.0 V")
        table, robot, _ = make()
        table.press_stop()
        self.refuses(table, robot, "does not answer")
        table, robot, _ = make()
        del robot.arms[Side.RED]
        self.refuses(table, robot, "not calibrated")

    def during(self, clock: SimClock, after_s: float, action) -> None:
        at = clock.now + after_s

        class Event:
            done = False

            def step(self, seconds: float) -> None:
                if not self.done and clock.now >= at:
                    self.done = True
                    action()

        clock.tables.insert(0, Event())  # type: ignore[arg-type]

    def test_stop_button_and_power_coming_back(self) -> None:
        # Released again at once, or only after the program has noticed
        for release_after in (0.0, 1.0):
            table, robot, clock = make(["e2"])
            robot.start()
            table.dropped_on_purpose = True

            def tap(table=table, clock=clock, wait=release_after) -> None:
                table.press_stop()
                if wait:
                    self.during(clock, wait, table.release_stop)
                else:
                    table.release_stop()

            self.during(clock, 3.0, tap)
            with self.assertRaisesRegex(Fault, "stop button"):
                robot.carry(Side.IVORY, "e2", "e4")
            clock.sleep(3)
            where = {k: s.position for k, s in table.servos.items()}
            with self.assertRaises(Fault):
                robot.carry(Side.IVORY, "e2", "e4")
            with self.assertRaises(Fault):
                robot.rest()
            clock.sleep(3)
            self.assertEqual(where, {k: s.position for k, s in table.servos.items()})
            self.assertFalse(any(s.torque for s in table.servos.values()))

    def test_stop_while_the_engine_thinks(self) -> None:
        table, robot, clock = make(["e2"])
        robot.start()
        table.press_stop()
        clock.sleep(1)
        table.release_stop()
        clock.sleep(1)
        with self.assertRaisesRegex(Fault, "lost its power"):
            robot.carry(Side.IVORY, "e2", "e4")

    def test_blocked_joint_freezes_both_arms(self) -> None:
        table, robot, clock = make(["e2"])
        robot.start()
        self.during(clock, 0.6, lambda: setattr(table.servos[Side.IVORY, "elbow"], "stuck", True))
        with self.assertRaisesRegex(Fault, "elbow"):
            robot.carry(Side.IVORY, "e2", "e4")
        table.servos[Side.IVORY, "elbow"].stuck = False
        clock.sleep(0.5)
        where = table.pose(Side.IVORY)
        clock.sleep(2)
        self.assertLess(math.dist(where, table.pose(Side.IVORY)), 0.01)
        self.assertTrue(table.servos[Side.IVORY, "shoulder"].torque)

    def test_pushed_arm_hot_servo_and_faults_stop(self) -> None:
        def hot(servo) -> None:
            servo.memory[63] = 70

        def broken(servo) -> None:
            servo.memory[65] = 1 << 3

        def pushed(servo) -> None:
            servo.stuck, servo.position = True, servo.position + 150

        for cause, text in ((hot, "hot"), (broken, "overcurrent"), (pushed, "moved by something")):
            table, robot, _ = make(["e2"])
            robot.start()
            cause(table.servos[Side.RED, "shoulder"])  # also for the arm that only rests
            with self.assertRaisesRegex(Fault, text):
                robot.carry(Side.IVORY, "e2", "e4")

    def test_servo_that_stops_short_is_nudged(self) -> None:
        table, robot, _ = make(["e2"])
        for name in ("shoulder", "elbow"):
            table.servos[Side.IVORY, name].droop = 12  # about one degree, 7 mm at the fingers
        robot.start()
        robot.carry(Side.IVORY, "e2", "a8")
        self.assertEqual(table.standing("a8"), "e2")

    def test_missed_piece_stops_with_the_head_up(self) -> None:
        table, robot, _ = make(["e2"])
        robot.start()
        with self.assertRaisesRegex(Fault, "nothing at c5"):
            robot.carry(Side.IVORY, "c5", "c6")
        self.assertGreater(table.value(Side.IVORY, "lift"), 50)

    def test_fingers_that_cannot_feel_do_not_stop_the_game(self) -> None:
        table, robot, _ = make(["e2"])
        for side, arm in robot.arms.items():
            robot.arms[side] = ArmCalibration(arm.joints, -0.4, -0.7)
        robot.start()
        robot.carry(Side.IVORY, "e2", "e4")
        self.assertEqual(table.standing("e4"), "e2")

    def test_no_swing_with_the_head_down_or_into_the_other_arm(self) -> None:
        table, robot, _ = make(["e2"])
        robot.start()
        robot._move(Side.IVORY, {"lift": 30})
        with self.assertRaisesRegex(Fault, "head is not up"):
            robot.rest()
        table, robot, _ = make()
        robot.start()
        robot._swing(Side.RED, pose_for(Side.RED, "e4"))
        with self.assertRaisesRegex(Fault, "too close"):
            robot._swing(Side.IVORY, pose_for(Side.IVORY, "e5"))

    def test_keyboard_stop_holds_still(self) -> None:
        table, robot, clock = make(["e2"])
        robot.start()

        def interrupt() -> None:
            raise KeyboardInterrupt

        self.during(clock, 0.5, interrupt)
        with self.assertRaises(KeyboardInterrupt):
            robot.carry(Side.IVORY, "e2", "e4")
        clock.tables.pop(0)
        clock.sleep(0.5)
        where = table.pose(Side.IVORY)
        clock.sleep(1)
        self.assertLess(math.dist(where, table.pose(Side.IVORY)), 0.01)
        with self.assertRaises(Fault):
            robot.rest()


if __name__ == "__main__":
    unittest.main()
