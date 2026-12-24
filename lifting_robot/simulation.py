"""Pretend servos and a pretend table, for tests and for ``--mock``.

The servos speak the real protocol byte by byte. Their horns are mounted at odd angles and
some turn backwards, so the calibration has something to find. The table knows where every
piece stands and raises ``Crash`` when a real one would have been knocked over or dropped.
"""

from __future__ import annotations

import math

from .bus import BIG, BROADCAST, PING, READ, SMALL, SYNC_WRITE, WRITE, Family, ServoBus
from .calibration import LIFT_MM_PER_TURN, SERVO_IDS, SQUARES, ArmCalibration, JointMap
from .calibration import fit_joints, grip_map, lift_map
from .geometry import (
    JOINTS, REST, Point, Pose, Side, clearance, forward, place_point, pose_for, to_world,
)


class Crash(AssertionError):
    pass


class SimClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.tables: list[Table] = []

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        steps = max(1, round(seconds / 0.01))
        for _ in range(steps):
            self.now += seconds / steps
            for table in self.tables:
                table.step(seconds / steps)


class SimServo:
    def __init__(self, family: Family, servo_id: int, position: float) -> None:
        self.family = family
        self.position = position  # in counts
        self.memory = bytearray(80)
        self.memory[2] = family.byte_order_mark
        self.memory[5] = servo_id
        self.memory[family.lock_address] = 1
        self.memory[62] = 120 if family is BIG else 60
        self.memory[63] = 30
        self.put(9, 0 if family is BIG else 20)
        self.put(11, 4095 if family is BIG else 1003)
        self.low, self.high = -math.inf, math.inf  # what stops the joint, in counts
        self.stuck = False
        self.droop = 0.0  # stops this many counts short, like a servo under load

    def put(self, address: int, value: int) -> None:
        self.memory[address : address + 2] = self.family.pack(value)

    def get(self, address: int) -> int:
        return self.family.unpack(bytes(self.memory[address : address + 2]))

    @property
    def id(self) -> int:
        return self.memory[5]

    @property
    def torque(self) -> bool:
        return self.memory[40] == 1

    def write(self, address: int, data: bytes) -> None:
        if address < 40 and self.memory[self.family.lock_address]:
            raise Crash(f"wrote to locked register {address}")
        if address == 40 and data[0] == 128:
            self.position = 2048.0
            self.put(56, 2048)
            return
        self.memory[address : address + len(data)] = data
        if address == 42:
            self.memory[40] = 1  # worst case: a goal alone switches the torque on

    def power_cycle(self) -> None:
        self.memory[40] = 0

    def step(self, seconds: float) -> None:
        if self.torque and not self.stuck:
            goal = min(max(self.get(42), self.get(9)), self.get(11))
            gap = goal - self.position
            gap = math.copysign(max(0.0, abs(gap) - self.droop), gap)
            fastest = (3000 if self.family is BIG else 2000) * seconds
            move = gap * min(1.0, seconds / 0.03)
            self.position += min(max(move, -fastest), fastest)
        self.position = min(max(self.position, self.low), self.high)
        self.put(56, min(max(round(self.position), 0), self.family.counts - 1))


class SimPort:
    """The serial port of an adapter with some servos on it."""

    def __init__(self, servos: list[SimServo]) -> None:
        self.servos = servos
        self.powered = True
        self.buffer = b""
        self.lose = 0  # answers to swallow, like a noisy cable

    def close(self) -> None:
        pass

    def reset_input_buffer(self) -> None:
        self.buffer = b""

    def read(self, size: int) -> bytes:
        data, self.buffer = self.buffer[:size], self.buffer[size:]
        return data

    def write(self, data: bytes) -> int:
        assert data[:2] == b"\xff\xff" and len(data) == data[3] + 4
        assert ~sum(data[2:-1]) & 0xFF == data[-1]
        if not self.powered:
            return len(data)
        target, instruction, params = data[2], data[4], data[5:-1]
        if instruction == SYNC_WRITE:
            assert target == BROADCAST
            address, size = params[0], params[1]
            for i in range(2, len(params), size + 1):
                for servo in self.servos:
                    if servo.id == params[i]:
                        servo.write(address, params[i + 1 : i + 1 + size])
            return len(data)
        for servo in self.servos:
            if servo.id != target:
                continue
            answer = b""
            if instruction == READ:
                answer = bytes(servo.memory[params[0] : params[0] + params[1]])
            elif instruction == WRITE:
                servo.write(params[0], params[1:])
            else:
                assert instruction == PING
            if self.lose:
                self.lose -= 1
                continue
            body = bytes([target, len(answer) + 2, 0]) + answer
            self.buffer += b"\xff\xff" + body + bytes([~sum(body) & 0xFF])
        return len(data)


# count = zero + per_unit * value for each joint, as the horns happen to sit
TRUE_MAPS = {
    Side.IVORY: {
        "shoulder": JointMap(1700, 1 / BIG.deg_per_count),
        "elbow": JointMap(2900, -1 / BIG.deg_per_count),
        "lift": JointMap(70, 360 / LIFT_MM_PER_TURN / SMALL.deg_per_count),
        "grip": JointMap(560, -1 / SMALL.deg_per_count),
    },
    Side.RED: {
        "shoulder": JointMap(2300, -1 / BIG.deg_per_count),
        "elbow": JointMap(1300, 1 / BIG.deg_per_count),
        "lift": JointMap(970, -360 / LIFT_MM_PER_TURN / SMALL.deg_per_count),
        "grip": JointMap(440, 1 / SMALL.deg_per_count),
    },
}
KNOB_STOP, EMPTY_STOP = -0.4, -2.0  # grip angles where the fingers stop
CATCH_MM = 4.0


class Table:
    """Both arms, the pieces and what happens when they meet."""

    def __init__(self, sides: tuple[Side, ...] = tuple(Side), places: list[str] | None = None) -> None:
        self.maps = {side: TRUE_MAPS[side] for side in sides}
        self.servos: dict[tuple[Side, str], SimServo] = {}
        for side in sides:
            pose = dict(zip(JOINTS, (REST[0] + 6, REST[1] - 8, 20.0, 5.0)))
            for name in JOINTS:
                family = BIG if name in ("shoulder", "elbow") else SMALL
                servo = SimServo(family, SERVO_IDS[side][name], self.maps[side][name].count(pose[name]))
                servo.step(0)
                self.servos[side, name] = servo
        self.ports = {
            family: SimPort([s for s in self.servos.values() if s.family is family]) for family in (BIG, SMALL)
        }
        # name of a piece -> where it stands
        self.pieces: dict[str, Point] = {place: place_point(place) for place in places or []}
        self.held: dict[Side, str | None] = {side: None for side in sides}
        self.closest = math.inf
        self.dropped_on_purpose = False

    def buses(self) -> dict[Family, ServoBus]:
        return {family: ServoBus(port, family, "simulated") for family, port in self.ports.items()}

    def value(self, side: Side, name: str) -> float:
        return self.maps[side][name].value(self.servos[side, name].position)

    def pose(self, side: Side) -> Pose:
        return self.value(side, "shoulder"), self.value(side, "elbow")

    def put_arm(self, side: Side, **values: float) -> None:
        """A person moves a limp arm by hand."""
        for name, value in values.items():
            servo = self.servos[side, name]
            servo.position = self.maps[side][name].zero + self.maps[side][name].per_unit * value
            servo.low, servo.high = -math.inf, math.inf
            servo.step(0)

    def press_stop(self) -> None:
        for port in self.ports.values():
            port.powered = False
        for servo in self.servos.values():
            servo.power_cycle()

    def release_stop(self) -> None:
        for port in self.ports.values():
            port.powered = True

    def step(self, seconds: float) -> None:
        for side in self.maps:
            self._stop_fingers(side)
        for servo in self.servos.values():
            servo.step(seconds)
        for side in self.maps:
            self._pieces(side)
        if len(self.maps) == 2:
            gap = clearance(self.pose(Side.IVORY), self.pose(Side.RED))
            self.closest = min(self.closest, gap)
            if gap < 5:
                raise Crash(f"the arms are {gap:.0f} mm apart")

    def _under(self, side: Side) -> tuple[str | None, float, Point]:
        tip = to_world(side, forward(self.pose(side)))
        near = [(math.dist(tip, at), name) for name, at in self.pieces.items() if name not in self.held.values()]
        miss, name = min(near, default=(math.inf, None))
        return name, miss, tip

    def _stop_fingers(self, side: Side) -> None:
        name, miss, _ = self._under(side)
        knob = self.held[side] or (name and miss < CATCH_MM and self.value(side, "lift") < 2)
        mapping, servo = self.maps[side]["grip"], self.servos[side, "grip"]
        stop = mapping.zero + mapping.per_unit * (KNOB_STOP if knob else EMPTY_STOP)
        if mapping.per_unit > 0:
            servo.low = stop
        else:
            servo.high = stop

    def _pieces(self, side: Side) -> None:
        lift, grip = self.value(side, "lift"), self.value(side, "grip")
        name, miss, tip = self._under(side)
        held = self.held[side]
        if held is None:
            if lift < 45 and name and CATCH_MM <= miss < 14:
                raise Crash(f"the {side.value} fingers came down {miss:.0f} mm beside {name}")
            if lift < 2 and grip < 0.2 and name and miss < CATCH_MM:
                self.held[side] = name
        else:
            self.pieces[held] = tip
            if lift < 45.4:
                for other, at in self.pieces.items():
                    if other != held and math.dist(at, tip) < 25:
                        raise Crash(f"the {side.value} arm set {held} down on {other}")
            if grip > 2:
                if lift > 2 and not self.dropped_on_purpose:
                    raise Crash(f"the {side.value} arm let go of {held} {lift:.0f} mm above the board")
                self.held[side] = None

    def standing(self, place: str) -> str | None:
        """The piece that stands on a place, if one does."""
        at = place_point(place)
        return next((name for name, spot in self.pieces.items() if math.dist(at, spot) < 5), None)


def true_calibration(table: Table) -> dict[Side, ArmCalibration]:
    """What a careful person would get from ``calibrate`` on this table."""
    arms = {}
    for side, maps in table.maps.items():
        samples = {}
        for square in SQUARES[side]:
            shoulder, elbow = pose_for(side, square)
            samples[square] = maps["shoulder"].count(shoulder), maps["elbow"].count(elbow)
        joints, _ = fit_joints(side, samples)
        joints["lift"] = lift_map(maps["lift"].count(0), maps["lift"].count(40))
        joints["grip"] = grip_map(maps["grip"].count(0), maps["grip"].count(20))
        arms[side] = ArmCalibration(joints, KNOB_STOP, EMPTY_STOP)
    return arms
