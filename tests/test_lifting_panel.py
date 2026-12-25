"""The console's buttons and lights: the button board's own program, and games run from it."""

import contextlib
import io
import queue
import tempfile
import threading
import time
import unittest
from collections.abc import Callable
from pathlib import Path
from unittest import mock

import chess

from chess_robot.players import RandomPlayer
from lifting_robot import bus, panel
from lifting_robot.game import Game
from lifting_robot.geometry import REST
from lifting_robot.panel import BUTTONS, Buttons, Panel, PanelLost
from lifting_robot.panel_board import main as firmware
from lifting_robot.pieces import PieceSet
from lifting_robot.robot import Robot
from lifting_robot.simulation import SimClock, Table, true_calibration


class FakeBoard:
    """The Pico's real program behind a pretend USB port."""

    def __init__(self) -> None:
        self.board = firmware.Board(0)
        self.out: queue.Queue[int] = queue.Queue()
        self.dead = False
        self.history: list[str] = []

    def write(self, data: bytes) -> None:
        if self.dead:
            return
        for char in data.decode():
            if answer := self.board.receive(char):
                self._send(answer)
        if not self.history or self.history[-1] != self.board.modes:
            self.history.append(self.board.modes)

    def _send(self, text: str) -> None:
        for byte in (text + "\r\n").encode():
            self.out.put(byte)

    def read(self, size: int) -> bytes:
        with contextlib.suppress(queue.Empty):
            return bytes([self.out.get(timeout=0.005)])
        return b""

    def reset_input_buffer(self) -> None: ...

    def close(self) -> None: ...

    def press(self, name: str) -> None:
        self._send(f"press {BUTTONS.index(name)}")

    def mode(self, name: str) -> str:
        return self.board.modes[BUTTONS.index(name)]


class BoardTest(unittest.TestCase):
    def test_bouncing_and_stuck_buttons(self) -> None:
        board = firmware.Board(0)
        up, held = [False] * 5, [False, False, True, False, False]
        stuck = [True, False, False, False, False]
        seen = [i for now in range(0, 200, 5) for i in board.presses(now, stuck)]
        self.assertEqual(seen, [])  # held since before it had power
        for now in range(200, 300, 5):
            self.assertEqual(board.presses(now, up), [])
        seen = [i for now in range(300, 330, 5) for i in board.presses(now, held if now // 5 % 2 else up)]
        self.assertEqual(seen, [])  # still bouncing
        seen = [i for now in range(330, 600, 5) for i in board.presses(now, held)]
        self.assertEqual(seen, [2])

    def test_lights_blink_and_go_out_when_the_computer_is_silent(self) -> None:
        board = firmware.Board(0)
        self.assertEqual([board.receive(c) for c in "who\n"][-1], "chess-panel 1")
        self.assertEqual([board.receive(c) for c in "lights 01200\n"][-1], "ok")
        self.assertIsNone([board.receive(c) for c in "lights 0190\n"][-1])
        self.assertEqual(board.lights(0), [False, True, True, False, False])
        self.assertEqual(board.lights(500), [False, True, False, False, False])
        self.assertEqual(board.lights(2500), [False] * 5)

    def test_servo_packets_never_go_to_the_button_board(self) -> None:
        ports = [mock.Mock(device="A", vid=0x1A86), mock.Mock(device="B", vid=bus.PICO), mock.Mock(device="C", vid=None)]
        with mock.patch("serial.tools.list_ports.comports", return_value=ports):
            self.assertEqual((bus.usb_ports(), bus.panel_ports()), (["A"], ["B"]))


class PanelGameTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.table, clock = Table(places=list(PieceSet().places.values())), SimClock()
        clock.tables.append(self.table)
        self.table.dropped_on_purpose = True
        quick = mock.patch.object(panel, "HANDS_OFF_S", 0.0)
        quick.start()
        self.addCleanup(quick.stop)
        self.robot = Robot(self.table.buses(), true_calibration(self.table), clock=clock)
        self.port = FakeBoard()
        self.panel = Panel(self.port)
        self.addCleanup(self.panel.close)
        self.said: list[str] = []
        players = (RandomPlayer(3), RandomPlayer(4))
        self.game = Game(self.robot, players, Path(folder.name) / "game.json", None, self.said.append)
        self.carries = 0
        self.at: dict[int, Callable[[], None]] = {}  # what happens during the n-th carry
        real_carry = self.robot.carry

        def carry(*args) -> None:
            self.carries += 1
            if self.carries in self.at:
                self.at[self.carries]()
                time.sleep(0.1)  # simulated motion takes no real time, but the press does
            real_carry(*args)

        self.robot.carry = carry  # type: ignore[method-assign]

    def torque(self) -> set[bool]:
        return {servo.torque for servo in self.table.servos.values()}

    def run_with(self, person: Callable[[], None], **kwargs) -> int:
        """The game runs here while the person presses buttons in a thread."""
        failed: list[BaseException] = []

        def act() -> None:
            try:
                person()
            except BaseException as exc:
                failed.append(exc)
                self.port.dead = True  # ends the game

        thread = threading.Thread(target=act, daemon=True)
        thread.start()
        try:
            return Buttons(self.panel, self.robot, self.game, self.said.append).play(**kwargs)
        finally:
            thread.join(10)
            if failed:
                raise failed[0]

    def expect(self, lights: dict[str, str]) -> None:
        """Waits until exactly these lights are on (1) or blinking (2)."""
        want = "".join(lights.get(name, "0") for name in BUTTONS)
        end = time.monotonic() + 20
        while self.port.board.modes != want:
            if time.monotonic() > end:
                raise AssertionError(f"lights are {self.port.board.modes}, not {want}: {self.said[-3:]}")
            time.sleep(0.002)
        time.sleep(0.05)  # the program is waiting by now

    def push(self, name: str, lights: dict[str, str]) -> None:
        self.expect(lights)
        self.port.press(name)

    def begin(self) -> None:
        self.push("setup", {"setup": "2"})
        self.push("start", {"start": "2"})

    def test_a_game_from_set_up_to_the_end(self) -> None:
        def person() -> None:
            self.expect({"setup": "2"})
            self.port.press("start")  # not its turn
            time.sleep(0.1)
            self.assertEqual(self.torque(), {False})
            self.begin()

        self.assertEqual(self.run_with(person, games=1, max_moves=4), 0)
        self.panel.close()
        self.assertEqual(self.port.history, ["00000", "20000", "10000", "02000", "01000", "00010", "00000"])
        self.assertEqual(self.game.number, 1)
        self.assertEqual(self.torque(), {False})
        self.assertIsNotNone(self.table.standing("e2"))

    def test_pause_go_on_pause_and_reset(self) -> None:
        self.at = {1: lambda: self.port.press("pause"), 2: lambda: self.port.press("pause")}

        def person() -> None:
            self.begin()
            self.expect({"start": "2", "pause": "1"})
            self.assertEqual((self.carries, self.game.board.ply(), self.torque()), (1, 1, {True}))
            self.port.press("start")
            while self.carries < 2:
                time.sleep(0.002)
            self.push("reset", {"start": "2", "pause": "1"})
            self.expect({"start": "2"})
            self.assertEqual(self.game.board, chess.Board())
            self.assertEqual(self.game.pieces.board().piece_map(), chess.Board().piece_map())
            self.port.press("reset")  # nothing to do
            time.sleep(0.1)
            self.port.press("start")

        self.assertEqual(self.run_with(person, games=2, max_moves=3), 0)
        self.assertIn("Every piece is home already.", self.said)
        self.assertIn("01100", self.port.history)

    def test_release_stops_moving_arms_then_lets_go(self) -> None:
        self.at = {2: lambda: self.port.press("release")}

        def person() -> None:
            self.begin()
            self.expect({"release": "2"})
            before = {key: servo.position for key, servo in self.table.servos.items() if key[1] != "grip"}
            self.assertIn(True, self.torque())
            self.port.press("release")
            self.expect({"setup": "2"})
            self.assertEqual(self.torque(), {False})
            self.assertEqual(self.game.board.ply(), 1)
            for (side, name), position in before.items():
                self.assertAlmostEqual(self.table.servos[side, name].position, position, delta=60)
            for side in self.robot.arms:  # the person folds the limp arms back
                self.table.put_arm(side, shoulder=REST[0], elbow=REST[1])
            self.begin()

        self.assertEqual(self.run_with(person, games=1, max_moves=2), 0)
        self.assertTrue(any("RELEASE button" in text for text in self.said))

    def test_release_at_standing_arms(self) -> None:
        def person() -> None:
            self.push("setup", {"setup": "2"})
            self.push("release", {"start": "2"})
            self.expect({"setup": "2"})
            self.assertEqual(self.torque(), {False})
            self.begin()

        self.assertEqual(self.run_with(person, games=1, max_moves=1), 0)

    def test_nothing_moves_right_after_a_press(self) -> None:
        def person() -> None:
            self.push("setup", {"setup": "2"})
            self.expect({"setup": "1"})
            time.sleep(0.2)
            self.assertEqual(self.torque(), {False})
            self.port.press("release")
            self.expect({"setup": "2"})
            panel.HANDS_OFF_S = 0.0
            self.begin()

        with mock.patch.object(panel, "HANDS_OFF_S", 5.0):
            self.assertEqual(self.run_with(person, games=1, max_moves=1), 0)

    def test_power_off_and_not_ready(self) -> None:
        def person() -> None:
            self.expect({"setup": "2"})
            self.table.power_off()
            self.port.press("setup")
            self.expect({"setup": "2", "release": "1"})
            self.table.power_on()
            self.port.press("setup")
            self.push("start", {"start": "2"})

        self.assertEqual(self.run_with(person, games=1, max_moves=1), 0)
        self.assertTrue(any("power switch on" in text for text in self.said))

    def test_lost_buttons_stop_the_arms(self) -> None:
        def unplug() -> None:
            self.port.dead = True
            time.sleep(1.0)

        self.at = {1: unplug}
        with mock.patch.object(panel, "LOST_S", 0.5), mock.patch.object(panel, "BEAT_S", 0.05):
            with self.assertRaises(PanelLost):
                self.run_with(self.begin, games=1, max_moves=2)
        self.assertFalse(self.robot.started)
        self.assertEqual(self.carries, 1)


class PanelCommandTest(unittest.TestCase):
    def test_swapped_wires_are_noticed(self) -> None:
        from lifting_robot.__main__ import main

        for swapped in (False, True):
            port = FakeBoard()
            board = Panel(port)
            real = port.write

            def write(data: bytes, port=port, real=real, swapped=swapped, seen=[""]) -> None:  # noqa: B006
                real(data)
                if port.board.modes != seen[0]:
                    seen[0] = port.board.modes
                    time.sleep(0.02)
                    if port.board.modes == "11111":
                        port.press("start")
                    elif "2" in port.board.modes:
                        port.press("reset" if swapped else BUTTONS[port.board.modes.index("2")])

            port.write = write  # type: ignore[method-assign]
            with (
                mock.patch("lifting_robot.__main__.find_panel", return_value=board),
                contextlib.redirect_stdout(io.StringIO()) as out,
            ):
                self.assertEqual(main(["panel"]), 1 if swapped else 0)
            self.assertIn("swapped" if swapped else "Good", out.getvalue())


if __name__ == "__main__":
    unittest.main()
