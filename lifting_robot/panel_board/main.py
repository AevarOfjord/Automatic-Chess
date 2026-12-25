"""Runs on the Raspberry Pi Pico in the console: reads five buttons, drives their lights.

Copy this file onto the Pico as ``main.py``; it needs MicroPython. See ../software.md.

It decides nothing. It tells the computer which button was pressed, and shows what the
computer asks for. When the computer has been silent for two seconds, every light goes out.

From the computer          Answer
who                        chess-panel 1
lights 01200               ok          (one digit per button: 0 off, 1 on, 2 blinking)
                           press 3     (by itself, when button 3 goes down; the first is 0)
"""

# SET UP, START, PAUSE, RESET, RELEASE. Each button joins its pin to ground.
BUTTON_PINS = (2, 3, 4, 5, 6)
LIGHT_PINS = (10, 11, 12, 13, 14)
SILENCE_MS = 2000
BLINK_MS = 400
STEADY_MS = 20  # a button has to be steady this long, because contacts bounce


class Board:
    """Everything but the pins, so that it can be tested on a computer."""

    def __init__(self, now):
        count = len(BUTTON_PINS)
        self.modes = "0" * count
        self.heard = now
        self.line = ""
        # Taken as pressed until seen released, so a stuck button never counts as a press
        self.down = [True] * count
        self.raw = [True] * count
        self.since = [now] * count

    def receive(self, char):
        """Takes one character from the computer, and returns the answer or None."""
        if char not in "\r\n":
            self.line = (self.line + char)[-40:]
            return None
        words, self.line = self.line.split(), ""
        if words == ["who"]:
            return "chess-panel 1"
        if len(words) == 2 and words[0] == "lights" and len(words[1]) == len(self.modes):
            if all(digit in "012" for digit in words[1]):
                self.modes = words[1]
                return "ok"
        return None

    def presses(self, now, levels):
        """The buttons that have just gone down, from what their pins say now."""
        new = []
        for i, level in enumerate(levels):
            if level != self.raw[i]:
                self.raw[i], self.since[i] = level, now
            elif level != self.down[i] and now - self.since[i] >= STEADY_MS:
                self.down[i] = level
                if level:
                    new.append(i)
        return new

    def lights(self, now):
        if now - self.heard > SILENCE_MS:
            return [False] * len(self.modes)
        blink = now // BLINK_MS % 2 == 0
        return [mode == "1" or (mode == "2" and blink) for mode in self.modes]


def run():
    import sys
    import time

    import select
    from machine import Pin

    buttons = [Pin(pin, Pin.IN, Pin.PULL_UP) for pin in BUTTON_PINS]
    lights = [Pin(pin, Pin.OUT, value=0) for pin in LIGHT_PINS]
    inbox = select.poll()
    inbox.register(sys.stdin, select.POLLIN)
    now, last = 0, time.ticks_ms()
    board = Board(now)
    while True:
        # A count of our own, because ticks_ms starts over after some days
        ticks = time.ticks_ms()
        now += time.ticks_diff(ticks, last)
        last = ticks
        while inbox.poll(0):
            answer = board.receive(sys.stdin.read(1))
            if answer:
                board.heard = now
                print(answer)
        for i in board.presses(now, [pin.value() == 0 for pin in buttons]):
            print("press", i)
        for pin, on in zip(lights, board.lights(now)):
            pin.value(on)
        time.sleep_ms(5)


if __name__ == "__main__":
    run()
