"""Moves the arms, and stops them when something is not as it should be.

Safety rules, all kept in this file:

* The servos stay limp until ``start`` is called, and only a person's go-ahead leads there.
* The computer sends every small step of a motion. If this program dies, the arms stop.
* Each step is compared with where the joints really are. A blocked, slow, hot, overloaded
  or silent servo freezes both arms.
* The console's power switch cuts servo power, whatever this program does. A servo that has lost power comes back limp, so a joint
  without torque means "stopped", even if power has already returned. Nothing here switches
  torque back on except ``start``.
* An arm swings only with its head up, and only if its path stays clear of the other arm.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Protocol

from chess_robot.logging_config import get_logger

from .bus import BIG, OVERLOAD_BIT, SMALL, BusError, Family, Reading, ServoBus
from .calibration import FAMILY, SERVO_IDS, ArmCalibration
from .geometry import GRIP_OPEN, JOINTS, LIFT_UP, LIMITS, REST, Pose, Side, clearance, pose_for, swing

log = get_logger("lifting")

Joint = tuple[Side, str]


class Clock(Protocol):
    def time(self) -> float: ...
    def sleep(self, seconds: float) -> None: ...


class RealClock:
    def time(self) -> float:
        return time.monotonic()

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)


@dataclass(frozen=True)
class Settings:
    """Starting values. None has been tried on a real arm yet."""

    speed: float = 1.0  # scales every speed below
    tick_s: float = 0.02
    # Fastest speed of each joint, in degrees or mm per second
    top_speed: tuple[tuple[str, float], ...] = (("shoulder", 60), ("elbow", 60), ("lift", 50), ("grip", 80))
    # How far a joint may trail behind the step it was given
    max_lag: tuple[tuple[str, float], ...] = (("shoulder", 15), ("elbow", 15), ("lift", 14), ("grip", 30))
    # How close to its target a joint has to end
    tolerance: tuple[tuple[str, float], ...] = (("shoulder", 0.4), ("elbow", 0.4), ("lift", 1.0), ("grip", 4.0))
    settle_s: float = 1.5
    # Share of full force the big servos may use. A person can hold the arm back at this.
    force: float = 0.5
    squeeze_deg: float = 4.0  # how far past contact the fingers aim while closing
    hold_deg: float = 2.0  # and while carrying
    max_celsius: int = 65
    clear_mm: float = 10.0
    lift_for_swing: float = 51.0  # the pieces are 45.4 mm tall
    rest_window_deg: float = 20.0


class Fault(RuntimeError):
    """The arms were stopped and stay stopped until a person has looked."""


class NotReady(RuntimeError):
    """Refused before anything moved."""


class Robot:
    def __init__(
        self,
        buses: dict[Family, ServoBus],
        arms: dict[Side, ArmCalibration],
        settings: Settings | None = None,
        clock: Clock | None = None,
    ) -> None:
        self.buses = buses
        self.arms = arms
        self.settings = settings or Settings()
        self.clock = clock or RealClock()
        self.goal: dict[Joint, float] = {}
        self.started = False
        self.fault = "the arms have not been started"
        # Called at every small step. What it raises stops the arms.
        self.watch: Callable[[], None] = lambda: None
        self._top_speed = dict(self.settings.top_speed)
        self._max_lag = dict(self.settings.max_lag)
        self._tolerance = dict(self.settings.tolerance)

    # --- single servos

    def _servo(self, joint: Joint) -> tuple[ServoBus, int]:
        side, name = joint
        return self.buses[FAMILY[name]], SERVO_IDS[side][name]

    def _map(self, joint: Joint):
        return self.arms[joint[0]].joints[joint[1]]

    def reading(self, joint: Joint) -> Reading:
        bus, servo = self._servo(joint)
        return bus.reading(servo)

    def _joints(self, side: Side | None = None) -> list[Joint]:
        return [(s, name) for s in self.arms if side in (None, s) for name in JOINTS]

    def _checked(self, joint: Joint) -> float:
        """The joint's value, after making sure the servo is powered and healthy."""
        label = f"{joint[0].value} {joint[1]}"
        try:
            reading = self.reading(joint)
        except BusError as exc:
            raise Fault(f"{label}: {exc}. Was the power switched off, or a cable pulled?") from exc
        if not reading.torque_on:
            raise Fault(f"{label}: the servo lost its power for a moment, as when it is switched off")
        # A servo that has squeezed a knob for a while reports overload and eases off by itself.
        problems = reading.problems(ignore=OVERLOAD_BIT if joint[1] == "grip" else 0)
        if problems:
            raise Fault(f"{label}: the servo reports {', '.join(problems)}")
        if reading.celsius > self.settings.max_celsius:
            raise Fault(f"{label}: the servo is {reading.celsius} C hot. Let it cool down")
        if reading.volts > FAMILY[joint[1]].max_volts:
            raise Fault(f"{label}: {reading.volts:.1f} V is too much for this servo. Unplug the power now")
        return self._map(joint).value(reading.position)

    # --- starting and stopping

    def look(self) -> dict[Joint, float]:
        """Where every joint is. Does not need power on the joints, and moves nothing."""
        return {joint: self._map(joint).value(self.reading(joint).position) for joint in self._joints()}

    def _find_all(self) -> None:
        """Every servo of a calibrated arm answers, and no arm is present that we know nothing about."""
        for family, bus in self.buses.items():
            for side in Side:
                for name in JOINTS:
                    if FAMILY[name] is not family:
                        continue
                    here = bus.ping(SERVO_IDS[side][name]) or bus.ping(SERVO_IDS[side][name])
                    if side in self.arms and not here:
                        raise NotReady(
                            f"the {side.value} {name} servo ({family.name} number {SERVO_IDS[side][name]}) does not "
                            "answer. Is the power switch on and the arm plugged in?"
                        )
                    if side not in self.arms and here:
                        raise NotReady(
                            f"the {side.value} arm is plugged in but not calibrated, so I can't keep clear of it. "
                            "Calibrate it, or unplug it and move it away"
                        )

    def check_start(self) -> None:
        """Raises ``NotReady`` with what a person has to put right. Moves nothing."""
        if not self.arms:
            raise NotReady("no arm is calibrated yet")
        for family in (BIG, SMALL):
            if family not in self.buses:
                raise NotReady(f"no {family.name} servo found on any USB adapter. Is the power on?")
        self._find_all()
        for joint in self._joints():
            side, name = joint
            family = FAMILY[name]
            reading = self.reading(joint)
            label = f"the {side.value} {name} servo"
            if not family.min_volts <= reading.volts <= family.max_volts:
                raise NotReady(f"{label} gets {reading.volts:.1f} V; it needs {family.min_volts} to {family.max_volts} V")
            if problems := reading.problems():
                raise NotReady(f"{label} reports {', '.join(problems)}. Switch the power off and on")
            value = self._map(joint).value(reading.position)
            if name in ("shoulder", "elbow"):
                target = REST[("shoulder", "elbow").index(name)]
                if abs(value - target) > self.settings.rest_window_deg:
                    raise NotReady(
                        f"the {side.value} arm is not in its rest place: its {name} is at {value:.0f} degrees "
                        f"and should be near {target:.0f}"
                    )

    def start(self) -> None:
        """Powers the joints where they are, raises the heads and goes to rest.

        Call it only after a person has said that the arms may move.
        """
        self.check_start()
        self.started, self.fault = False, "starting did not finish"
        self.goal.clear()
        with self._guard():
            for joint in self._joints():
                bus, servo = self._servo(joint)
                count = min(max(bus.reading(servo).position, 0), bus.family.counts - 1)
                # First the goal, then the torque, so that the joint holds still.
                bus.set_goal(servo, count)
                bus.set_torque_limit(servo, self.settings.force)
                bus.set_torque(servo, True)
                self.goal[joint] = self._map(joint).value(count)
            self.started = True
            for side in self.arms:
                self._move(side, {"lift": LIFT_UP})
            for side in self.arms:
                self._move(side, {"grip": GRIP_OPEN})
                self._swing(side, REST)
        self.fault = ""

    @contextmanager
    def _guard(self) -> Iterator[None]:
        """Whatever goes wrong inside, the arms stop and stay stopped."""
        try:
            yield
        except BaseException as exc:
            self.freeze(str(exc) or type(exc).__name__)
            if isinstance(exc, BusError):
                raise Fault(f"{exc}. Was the power switched off, or a cable pulled?") from exc
            raise

    def freeze(self, reason: str) -> None:
        """Holds every joint that still has torque where it is now."""
        self.started = False
        self.fault = reason
        for joint in self._joints():
            bus, servo = self._servo(joint)
            try:
                reading = bus.reading(servo)
                # A goal could wake up a servo that has just got its power back. Leave those limp.
                if reading.torque_on and joint[1] != "grip":
                    bus.set_goal(servo, min(max(reading.position, 0), bus.family.counts - 1))
            except BusError:
                continue

    def relax(self) -> None:
        """Lets every joint go limp. The head may sink and a held piece may drop."""
        self.started = False
        self.fault = self.fault or "the arms are limp"
        failed = []
        for joint in self._joints():
            bus, servo = self._servo(joint)
            try:
                bus.set_torque(servo, False)
            except BusError:
                failed.append(f"{joint[0].value} {joint[1]}")
        if failed:
            log.warning("no answer while letting go: %s", ", ".join(failed))

    def close(self) -> None:
        for bus in self.buses.values():
            bus.close()

    # --- motion

    def _move(self, side: Side, targets: dict[str, float], *, arrive: bool = True) -> None:
        """Moves joints of one arm so that they start and stop together."""
        if not self.started:
            raise Fault(f"the arms are stopped: {self.fault}")
        joints: list[Joint] = [(side, name) for name in targets]
        for joint in self._joints():
            value = self._checked(joint)
            if joint[1] != "grip" and abs(value - self.goal[joint]) > self._max_lag[joint[1]] / 2:
                raise Fault(f"the {joint[0].value} {joint[1]} was moved by something else")
        start = {joint: self.goal[joint] for joint in joints}
        end = {(side, name): value for name, value in targets.items()}
        # A smooth start and stop has its peak speed at 1.875 times the average.
        duration = max(
            [1.875 * abs(end[j] - start[j]) / (self._top_speed[j[1]] * self.settings.speed) for j in joints] + [0.1]
        )
        began = self.clock.time()
        while True:
            self.watch()
            f = min(1.0, (self.clock.time() - began) / duration)
            smooth = f**3 * (10 - 15 * f + 6 * f**2)
            self._command({j: start[j] + (end[j] - start[j]) * smooth for j in joints})
            self.clock.sleep(self.settings.tick_s)
            for joint in joints:
                lag = abs(self._checked(joint) - self.goal[joint])
                if lag > self._max_lag[joint[1]]:
                    raise Fault(f"the {side.value} {joint[1]} cannot follow. Is something in the way?")
            if f >= 1:
                break
        if arrive:
            self._arrive(end)

    def _command(self, goals: dict[Joint, float]) -> None:
        per_bus: dict[Family, dict[int, int]] = {}
        for joint, value in goals.items():
            bus, servo = self._servo(joint)
            per_bus.setdefault(bus.family, {})[servo] = self._map(joint).count(value)
        for family, counts in per_bus.items():
            self.buses[family].set_goals(counts)
        self.goal.update(goals)

    def _arrive(self, end: dict[Joint, float]) -> None:
        """Waits until the joints stand still on target, and nudges those that stop short."""
        deadline = self.clock.time() + self.settings.settle_s
        while True:
            self.watch()
            self.clock.sleep(0.1)
            off = {joint: target - self._checked(joint) for joint, target in end.items()}
            late = {j: miss for j, miss in off.items() if abs(miss) > self._tolerance[j[1]]}
            if not late:
                return
            if self.clock.time() > deadline:
                joint, miss = max(late.items(), key=lambda item: abs(item[1]))
                unit = "mm" if joint[1] == "lift" else "degrees"
                raise Fault(f"the {joint[0].value} {joint[1]} stopped {abs(miss):.1f} {unit} from its target")
            nudged = {}
            for joint, miss in late.items():
                room = 5 * self._tolerance[joint[1]]
                goal = self.goal[joint] + miss / 2
                nudged[joint] = min(max(goal, end[joint] - room), end[joint] + room)
            self._command(nudged)

    def _swing(self, side: Side, pose: Pose) -> None:
        for name, value in zip(("shoulder", "elbow"), pose):
            low, high = LIMITS[name]
            if not low <= value <= high:
                raise Fault(f"{name} at {value:.0f} degrees is past its limit")
        if self._checked((side, "lift")) < self.settings.lift_for_swing:
            raise Fault(f"the {side.value} head is not up, so the arm must not swing")
        if side.other in self.arms:
            here = self.goal[side, "shoulder"], self.goal[side, "elbow"]
            other = self._checked((side.other, "shoulder")), self._checked((side.other, "elbow"))
            if min(clearance(p, other, side) for p in swing(here, pose)) < self.settings.clear_mm:
                raise Fault(f"the {side.value} arm would come too close to the {side.other.value} arm")
        self._move(side, {"shoulder": pose[0], "elbow": pose[1]})

    # --- what the game uses

    def rest(self) -> None:
        """Brings every arm to its rest place. At most one is ever away from it."""
        with self._guard():
            for side in self.arms:
                self._swing(side, REST)

    def hover(self, side: Side, place: str) -> None:
        """Holds the open fingers above a place."""
        with self._guard():
            self._rest_other(side)
            self._swing(side, pose_for(side, place))

    def _rest_other(self, side: Side) -> None:
        if side.other in self.arms:
            goal = self.goal.get((side.other, "shoulder")), self.goal.get((side.other, "elbow"))
            if None in goal or max(abs(goal[0] - REST[0]), abs(goal[1] - REST[1])) > 3:  # type: ignore[operator]
                self._swing(side.other, REST)

    def carry(self, side: Side, source: str, destination: str) -> None:
        """Picks up the piece on one place and sets it down on another."""
        start, end = pose_for(side, source), pose_for(side, destination)
        with self._guard():
            self._rest_other(side)
            self._move(side, {"grip": GRIP_OPEN})
            self._swing(side, start)
            self._move(side, {"lift": 0.0})
            self._close_fingers(side, source)
            self._move(side, {"lift": LIFT_UP})
            self._feel(side, f"the piece from {source} slipped out of the fingers")
            self._swing(side, end)
            self._feel(side, f"the piece from {source} was dropped on the way to {destination}")
            self._move(side, {"lift": 0.0})
            self._move(side, {"grip": GRIP_OPEN})
            self._move(side, {"lift": LIFT_UP})

    def _close_fingers(self, side: Side, place: str) -> None:
        contact = self.press(side)
        arm = self.arms[side]
        if arm.feels_pieces and contact < arm.empty_below:
            self._move(side, {"grip": GRIP_OPEN})
            self._move(side, {"lift": LIFT_UP})
            raise Fault(f"the fingers closed on nothing at {place}")

    def press(self, side: Side) -> float:
        """Closes the fingers until they stop, eases off to a holding force, and says where they stopped."""
        knob = self.arms[side].grip_on_knob or 0.0
        self._move(side, {"grip": knob - self.settings.squeeze_deg}, arrive=False)
        self.clock.sleep(0.3)
        contact = self._checked((side, "grip"))
        if contact > knob + 6:
            raise Fault(f"the {side.value} fingers did not close. Is something between them?")
        self._command({(side, "grip"): max(contact, knob - self.settings.squeeze_deg) - self.settings.hold_deg})
        return contact

    def _feel(self, side: Side, message: str) -> None:
        arm = self.arms[side]
        if arm.feels_pieces and self._checked((side, "grip")) < arm.empty_below:
            raise Fault(message)

