"""The console's five buttons and their lights, and playing with them instead of the keyboard.

A **blinking** light means "press me next". A **steady** one shows what is going on.

======== ====== ==================================================================
SET UP   blue   Powers the arms, checks every servo and goes to the rest place
START    green  Plays, or goes on after a pause
PAUSE    yellow Finishes the move in hand, then waits with the arms at rest
RESET    white  Brings every piece home. Only while ready or paused
RELEASE  red    While the arms move: they stop at once. When they stand: they go limp
======== ====== ==================================================================

The arms wait three seconds after a press before they move, and RELEASE calls it off.

None of these cuts the power, and all of them need this program to be running. Only the
console's power switch stops the arms whatever the program does.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from .bus import BusError, Port, panel_ports
from .game import Game
from .robot import Fault, NotReady, Robot

BUTTONS = ("setup", "start", "pause", "reset", "release")
LABELS = {"setup": "SET UP", "start": "START", "pause": "PAUSE", "reset": "RESET", "release": "RELEASE"}
OFF, ON, BLINK = "0", "1", "2"
HELLO = "chess-panel 1"
BEAT_S = 0.5  # how often the lights are sent, so that both ends notice when the other is gone
LOST_S = 2.5
HANDS_OFF_S = 3.0  # the red arm swings over the end of the console, so nothing moves right after a press


class PanelLost(RuntimeError):
    """The buttons do not answer any more, so nobody could pause or stop with them."""


class Panel:
    """The button board. A thread of its own keeps talking to it while the arms move."""

    def __init__(self, port: Port) -> None:
        self.port = port
        self._modes = OFF * len(BUTTONS)
        self._pressed: list[str] = []
        self._change = threading.Condition()
        self._closing = False
        self._lost = ""
        self._thread = threading.Thread(target=self._talk, name="panel", daemon=True)
        self._thread.start()

    # --- the thread

    def _talk(self) -> None:
        line = b""
        sent = ""
        answered = time.monotonic()
        next_beat = 0.0
        try:
            while not self._closing:
                now = time.monotonic()
                if self._modes != sent or now >= next_beat:
                    sent, next_beat = self._modes, now + BEAT_S
                    self.port.write(f"lights {sent}\n".encode())
                line += self.port.read(1)
                if line.endswith(b"\n"):
                    words, line = line.decode("ascii", "replace").split(), b""
                    if words == ["ok"]:
                        answered = time.monotonic()
                    elif len(words) == 2 and words[0] == "press" and words[1] in "01234":
                        with self._change:
                            self._pressed.append(BUTTONS[int(words[1])])
                            self._change.notify_all()
                if time.monotonic() - answered > LOST_S:
                    raise OSError("no answer")
            self.port.write(f"lights {OFF * len(BUTTONS)}\n".encode())
        except Exception as exc:  # whatever it is, the arms must hear about it
            with self._change:
                self._lost = str(exc) or type(exc).__name__
                self._change.notify_all()

    # --- for the program

    def check(self) -> None:
        if self._lost:
            raise PanelLost(f"the buttons on the console do not answer ({self._lost})")

    def lights(self, **modes: str) -> None:
        """Sets every light; those that are not named go out."""
        self._modes = "".join(modes.get(name, OFF) for name in BUTTONS)

    def take(self, name: str) -> bool:
        """Whether a button was pressed since the last time it was asked for."""
        with self._change:
            hit = name in self._pressed
            self._pressed = [other for other in self._pressed if other != name]
            return hit

    def wait(self, *names: str) -> str:
        """Waits for one of these. Presses from before do not count."""
        with self._change:
            self._pressed.clear()
            while True:
                self.check()
                for name in self._pressed:
                    if name in names:
                        self._pressed.clear()
                        return name
                self._pressed.clear()
                self._change.wait(0.2)

    def close(self) -> None:
        self._closing = True
        self._thread.join(2)
        self.port.close()


def find_panel() -> Panel | None:
    """The button board, if one is plugged in."""
    for device in panel_ports():
        if port := _greet(device):
            return Panel(port)
        print(f"There is a button board on {device}, but it does not answer. Unplug its USB lead and plug it in again.")
    return None


def _greet(device: str) -> Port | None:
    import serial

    try:
        port = serial.Serial(device, 115200, timeout=0.05, write_timeout=0.5)
    except (OSError, ValueError) as exc:
        raise BusError(f"cannot open {device}: {exc}") from exc
    try:
        port.reset_input_buffer()
        port.write(b"\nwho\n")
        heard, end = b"", time.monotonic() + 1.5
        while time.monotonic() < end:
            heard += port.read(1)
            if HELLO.encode() in heard:
                return port
    except OSError:
        pass
    port.close()
    return None


class _LetGo(Exception):
    """Someone at standing arms wants them limp."""


class Buttons:
    """A game that is run from the console."""

    def __init__(self, panel: Panel, robot: Robot, game: Game, say: Callable[[str], None] = print) -> None:
        self.panel = panel
        self.robot = robot
        self.game = game
        self.say = say
        self.pausing = False
        self.doing = ""
        robot.watch = self.watch
        game.between = self.between

    def play(self, games: int | None = None, max_moves: int | None = None) -> int:
        while True:
            try:
                self.set_up()
                self.say("Ready. START plays, RESET brings every piece home, RELEASE lets the arms go limp.")
                self.stand("start", "reset", "release")
                self.game.run(games, max_moves)
                self.robot.relax()
                return 0
            except _LetGo:
                self.robot.relax()
                self.say("\nThe arms are limp.")
            except Fault as exc:
                self.say(f"\nSTOPPED: {exc}.")
                self.let_go()

    # --- standing still

    def set_up(self) -> None:
        self.say(
            "\nThe table has to look like this:\n\n" + self.game.describe() + "\n\n"
            "Before you press SET UP:\n"
            "  1. The power switch is on and lit.\n"
            "  2. No piece is in the fingers.\n"
            "  3. Turn each arm by hand to its rest place: off the board, folded out to its owner's right.\n"
            "  4. Keep hands clear, with one hand near the power switch."
        )
        trouble = OFF
        while True:
            self.panel.lights(setup=BLINK, release=trouble)
            self.panel.wait("setup")
            self.panel.lights(setup=ON)
            self.pausing, self.doing = False, ""
            self.hands_off()
            try:
                self.robot.start()
                self.game.save()
                return
            except (NotReady, BusError) as exc:
                self.say(f"Not yet: {exc}.")
                trouble = ON

    def stand(self, *choices: str, pause: str = OFF) -> None:
        """Waits at standing arms until START."""
        while True:
            self.panel.lights(start=BLINK, pause=pause)
            choice = self.panel.wait(*choices)
            self.pausing, self.doing = False, ""
            if choice == "release":
                raise _LetGo
            self.panel.lights(**{choice: ON})
            if choice == "start":
                self.hands_off()
                return
            if not self.game.abandon():
                self.say("Every piece is home already.")
                continue
            self.hands_off()
            self.game.reset()
            pause = OFF
            self.say("Every piece is home. START begins a new game.")

    def hands_off(self) -> None:
        """Time to take the hand away from the console."""
        self.say(f"Hands clear: the arms move in {HANDS_OFF_S:g} seconds. RELEASE calls it off.")
        end = time.monotonic() + HANDS_OFF_S
        while time.monotonic() < end:
            self.panel.check()
            if self.panel.take("release"):
                raise _LetGo
            time.sleep(0.02)

    def let_go(self) -> None:
        """After a fault: the arms hold still until someone is there to take the piece."""
        self.panel.lights(release=BLINK)
        self.say(
            "The arms hold still. Take any piece out of the fingers, then press RELEASE.\n"
            "The arms go limp then, and the heads may sink."
        )
        self.panel.wait("release")
        self.robot.relax()

    # --- while the arms work

    def watch(self) -> None:
        """Called at every small step of a motion."""
        self.panel.check()
        if self.panel.take("release"):
            raise Fault("the RELEASE button was pressed")
        if self.panel.take("pause") and self.doing and not self.pausing:
            self.pausing = True
            self.show()

    def show(self) -> None:
        self.panel.lights(**{self.doing: ON}, pause=ON if self.pausing else OFF)

    def between(self, doing: str) -> None:
        """Called before every move ("start") and before every piece that goes home ("reset")."""
        self.watch()
        if doing != self.doing:
            self.doing = doing
            self.show()
        if not self.pausing:
            return
        self.robot.rest()
        self.say("Paused. START goes on" + (", RESET brings every piece home" if doing == "start" else "") + ".")
        self.stand("start", "release", *(["reset"] if doing == "start" else []), pause=ON)
        self.doing = doing
        self.show()
