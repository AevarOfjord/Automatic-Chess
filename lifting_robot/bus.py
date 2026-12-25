"""Talks to Feetech/Waveshare serial bus servos through a USB servo adapter.

Two families are used, and they differ in more than size: the ST3215 sends its low byte
first and has 4096 steps in a full turn, the SC09 sends its high byte first and has 1024
steps in 300 degrees. Register addresses are from Waveshare's memory maps:
https://docs.waveshare.com/Memory_Map_Explanation/ST_Servo_Memory_Map_Explanation
https://docs.waveshare.com/Memory_Map_Explanation/SC_Servo_Memory_Map_Explanation
"""

from __future__ import annotations

import time
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Protocol

BAUD = 1_000_000
BROADCAST = 0xFE
PING, READ, WRITE, SYNC_WRITE = 1, 2, 3, 0x83

# Registers that both families share
ADDR_BYTE_ORDER = 2
ADDR_ID = 5
ADDR_LIMITS = 9
ADDR_TORQUE = 40
ADDR_GOAL = 42
ADDR_POSITION = 56
ADDR_STATUS = 65
# Only in the ST3215. In the SC09, address 48 is the lock.
ADDR_ST_TORQUE_LIMIT = 48
TORQUE_SET_MIDDLE = 128

STATUS_BITS = {0: "supply voltage", 1: "position sensor", 2: "overheated", 3: "overcurrent", 5: "overloaded"}
OVERLOAD_BIT = 1 << 5


class BusError(RuntimeError):
    """A servo did not answer, or its answer was damaged."""


@dataclass(frozen=True)
class Family:
    name: str
    byte_order_mark: int  # what register 2 holds
    big_endian: bool
    counts: int
    degrees: float
    lock_address: int
    min_volts: float
    max_volts: float

    @property
    def deg_per_count(self) -> float:
        return self.degrees / self.counts

    def pack(self, value: int) -> bytes:
        return value.to_bytes(2, "big" if self.big_endian else "little")

    def unpack(self, data: bytes) -> int:
        return int.from_bytes(data, "big" if self.big_endian else "little")


BIG = Family("ST3215", 0, False, 4096, 360.0, 55, 9.5, 13.0)
SMALL = Family("SC09", 1, True, 1024, 300.0, 48, 4.8, 7.5)
FAMILIES = {family.byte_order_mark: family for family in (BIG, SMALL)}


@dataclass(frozen=True)
class Reading:
    torque_on: bool
    position: int
    load: float  # share of full drive, 0 to 1
    volts: float
    celsius: int
    status: int

    def problems(self, ignore: int = 0) -> list[str]:
        bits = self.status & ~ignore
        return [STATUS_BITS.get(i, f"status bit {i}") for i in range(8) if bits >> i & 1]


class Port(Protocol):
    def write(self, data: bytes) -> Any: ...
    def read(self, size: int) -> bytes: ...
    def reset_input_buffer(self) -> None: ...
    def close(self) -> None: ...


def packet(servo: int, instruction: int, params: bytes = b"") -> bytes:
    body = bytes([servo, len(params) + 2, instruction]) + params
    return b"\xff\xff" + body + bytes([~sum(body) & 0xFF])


class ServoBus:
    """One adapter with servos of one family on it."""

    def __init__(self, port: Port, family: Family, name: str = "") -> None:
        self.port = port
        self.family = family
        self.name = name

    def close(self) -> None:
        self.port.close()

    # --- packets

    def _answer(self, servo: int, length: int) -> bytes:
        """The parameters of a status packet from ``servo``."""
        head = self.port.read(5)
        if len(head) < 5:
            raise BusError(f"{self.family.name} servo {servo} does not answer")
        if head[:2] != b"\xff\xff" or head[2] != servo or head[3] != length + 2:
            raise BusError(f"damaged answer from {self.family.name} servo {servo}")
        rest = self.port.read(length + 1)
        if len(rest) != length + 1 or ~sum(head[2:] + rest[:-1]) & 0xFF != rest[-1]:
            raise BusError(f"damaged answer from {self.family.name} servo {servo}")
        return rest[:-1]

    def _exchange(self, servo: int, instruction: int, params: bytes, length: int, tries: int) -> bytes:
        for attempt in range(tries):
            try:
                self.port.reset_input_buffer()
                self.port.write(packet(servo, instruction, params))
                return self._answer(servo, length)
            except OSError as exc:  # the USB adapter was unplugged
                raise BusError(f"lost the {self.family.name} servo adapter: {exc}") from exc
            except BusError:
                if attempt == tries - 1:
                    raise
        raise AssertionError("unreachable")

    def ping(self, servo: int) -> bool:
        try:
            self._exchange(servo, PING, b"", 0, 1)
            return True
        except BusError:
            return False

    def read(self, servo: int, address: int, length: int, tries: int = 3) -> bytes:
        return self._exchange(servo, READ, bytes([address, length]), length, tries)

    def write(self, servo: int, address: int, data: bytes) -> None:
        self._exchange(servo, WRITE, bytes([address]) + data, 0, 3)

    # --- what the robot needs

    def scan(self, ids: Iterable[int] = range(254)) -> list[int]:
        return [servo for servo in ids if self.ping(servo)]

    def reading(self, servo: int) -> Reading:
        start = ADDR_TORQUE
        data = self.read(servo, start, 27)

        def word(address: int) -> int:
            return self.family.unpack(data[address - start : address - start + 2])

        position = word(ADDR_POSITION)
        if not self.family.big_endian and position & 0x8000:
            position = -(position & 0x7FFF)
        return Reading(
            torque_on=data[0] == 1,
            position=position,
            load=(word(60) & 0x3FF) / 1000,
            volts=data[62 - start] / 10,
            celsius=data[63 - start],
            status=data[ADDR_STATUS - start],
        )

    def set_torque(self, servo: int, on: bool) -> None:
        self.write(servo, ADDR_TORQUE, bytes([1 if on else 0]))

    def set_torque_limit(self, servo: int, share: float) -> None:
        """Caps the force of a big servo until its next power cycle. Small ones have no such setting."""
        if self.family is BIG:
            self.write(servo, ADDR_ST_TORQUE_LIMIT, self.family.pack(round(share * 1000)))

    def set_goal(self, servo: int, position: int) -> None:
        self.write(servo, ADDR_GOAL, self.family.pack(self._checked(position)))

    def set_goals(self, goals: dict[int, int]) -> None:
        """Gives several servos their goals in one packet, so they start together. No answer."""
        body = b"".join(bytes([i]) + self.family.pack(self._checked(p)) for i, p in goals.items())
        try:
            self.port.write(packet(BROADCAST, SYNC_WRITE, bytes([ADDR_GOAL, 2]) + body))
        except OSError as exc:
            raise BusError(f"lost the {self.family.name} servo adapter: {exc}") from exc

    def _checked(self, position: int) -> int:
        if not 0 <= position < self.family.counts:
            raise ValueError(f"{self.family.name} position {position} is outside 0..{self.family.counts - 1}")
        return position

    # --- settings that survive a power cycle

    def _save(self, servo: int, address: int, data: bytes, new_id: int | None = None) -> None:
        self.write(servo, self.family.lock_address, b"\0")
        try:
            if new_id is None:
                self.write(servo, address, data)
            else:
                # The answer may come from the old or the new number, so don't rely on it.
                self.port.write(packet(servo, WRITE, bytes([address]) + data))
                time.sleep(0.05)
        finally:
            self.write(servo if new_id is None else new_id, self.family.lock_address, b"\1")

    def change_id(self, servo: int, new_id: int) -> None:
        self._save(servo, ADDR_ID, bytes([new_id]), new_id)

    def save_limits(self, servo: int, low: int, high: int) -> None:
        self._save(servo, ADDR_LIMITS, self.family.pack(self._checked(low)) + self.family.pack(self._checked(high)))
        if self.read(servo, ADDR_LIMITS, 4) != self.family.pack(low) + self.family.pack(high):
            raise BusError(f"{self.family.name} servo {servo} did not keep its limits")

    def call_this_the_middle(self, servo: int) -> None:
        """Makes a big servo count its present position as 2048, so its travel never passes zero."""
        if self.family is not BIG:
            raise ValueError("only the ST3215 can do this")
        self._save(servo, ADDR_TORQUE, bytes([TORQUE_SET_MIDDLE]))
        self.set_torque(servo, False)
        time.sleep(0.05)
        if abs(self.reading(servo).position - 2048) > 40:
            raise BusError(f"{self.family.name} servo {servo} did not take its new middle position")


def detect_family(port: Port, ids: Iterable[int] = range(254)) -> tuple[Family, int] | None:
    """The family of the first servo that answers on a port, and its number."""
    probe = ServoBus(port, BIG)
    for servo in ids:
        if probe.ping(servo):
            mark = probe.read(servo, ADDR_BYTE_ORDER, 1)[0]
            if mark not in FAMILIES:
                raise BusError(f"servo {servo} is of an unknown kind")
            return FAMILIES[mark], servo
    return None


def open_serial(device: str) -> Port:
    import serial

    try:
        return serial.Serial(device, BAUD, timeout=0.02, write_timeout=0.2)
    except (OSError, ValueError) as exc:
        raise BusError(f"cannot open {device}: {exc}") from exc


PICO = 0x2E8A  # USB maker number of the Raspberry Pi Pico behind the console's buttons


def usb_ports() -> list[str]:
    """Where a servo adapter may be. A servo packet would stop the button board's program, so not there."""
    from serial.tools import list_ports

    return sorted(port.device for port in list_ports.comports() if port.vid not in (None, PICO))


def panel_ports() -> list[str]:
    from serial.tools import list_ports

    return sorted(port.device for port in list_ports.comports() if port.vid == PICO)


def connect(devices: list[str], ids: Iterable[int] = range(1, 5)) -> dict[Family, ServoBus]:
    """Opens the adapters and finds out which one has the big servos and which the small."""
    found: dict[Family, ServoBus] = {}
    ids = list(ids)
    try:
        for device in devices:
            port = open_serial(device)
            try:
                hit = detect_family(port, ids)
            except BusError:
                port.close()
                raise
            if hit is None:
                port.close()
                continue
            if hit[0] in found:
                port.close()
                raise BusError(f"two adapters have {hit[0].name} servos: {found[hit[0]].name} and {device}")
            found[hit[0]] = ServoBus(port, hit[0], device)
    except BusError:
        for bus in found.values():
            bus.close()
        raise
    return found
