"""PC side of the "place the arm at rest by hand" confirmation."""

from __future__ import annotations

import argparse
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from chess_robot import __main__ as cli
from chess_robot.config import ArmId, RobotConfig
from chess_robot.hardware import DualArmHardware, MotionFault
from chess_robot.protocol import Action, ArmCommand, ArmResponse, Status
from chess_robot.transport import GatewayTransport


class UnpoweredArm(GatewayTransport):
    """Answers HOME like the firmware does after power-up."""

    def __init__(self, confirmed_reply: str = "") -> None:
        self.known: set[ArmId] = set()
        self.commands: list[ArmCommand] = []
        self.confirmed_reply = confirmed_reply

    def exchange(self, command: ArmCommand, timeout_s: float) -> ArmResponse:
        self.commands.append(command)
        detail = ""
        if command.payload.get("at_rest"):
            detail = self.confirmed_reply
            if not detail:
                self.known.add(command.arm)
        elif command.action is Action.HOME and command.arm not in self.known:
            detail = "position unknown"
        status = Status.FAULT if detail else Status.DONE
        return ArmResponse(command.command_id, command.arm, status, detail)


class RestConfirmationTests(unittest.TestCase):
    def hardware(self, transport: GatewayTransport, answer: bool | None) -> DualArmHardware:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.asked: list[ArmId] = []

        def confirm(arm: ArmId) -> bool:
            self.asked.append(arm)
            return bool(answer)

        return DualArmHardware(
            config=RobotConfig(journal_path=Path(tmp.name) / "j.jsonl"),
            transport=transport,
            confirm_at_rest=None if answer is None else confirm,
        )

    @staticmethod
    def homes(arm: UnpoweredArm) -> list[dict]:
        return [c.payload for c in arm.commands if c.action is Action.HOME]

    def test_home_asks_the_operator_then_confirms_to_the_arm(self) -> None:
        arm = UnpoweredArm()
        self.hardware(arm, answer=True).home(ArmId.WHITE)
        self.assertEqual(self.asked, [ArmId.WHITE])
        self.assertEqual(self.homes(arm), [{}, {"at_rest": True}])

    def test_home_does_not_ask_when_the_arm_knows_its_position(self) -> None:
        arm = UnpoweredArm()
        arm.known.add(ArmId.WHITE)
        self.hardware(arm, answer=True).home(ArmId.WHITE)
        self.assertEqual(self.asked, [])

    def test_home_never_confirms_when_the_operator_says_no_or_cannot_be_asked(self) -> None:
        for answer in (False, None):
            arm = UnpoweredArm()
            with self.assertRaisesRegex(MotionFault, "rest"):
                self.hardware(arm, answer=answer).home(ArmId.WHITE)
            self.assertEqual(self.homes(arm), [{}])

    def test_a_confirmed_home_is_never_resent(self) -> None:
        # The arm may have been moved again by the time a timeout is noticed.
        arm = UnpoweredArm(confirmed_reply="gateway timeout")
        with self.assertRaises(MotionFault):
            self.hardware(arm, answer=True).home(ArmId.WHITE)
        self.assertEqual(sum("at_rest" in c.payload for c in arm.commands), 1)


class PromptTests(unittest.TestCase):
    def ask(self, **stdin: object) -> bool:
        with mock.patch("builtins.input", **stdin), contextlib.redirect_stdout(io.StringIO()):
            return cli.confirm_at_rest(ArmId.WHITE)

    def test_only_an_explicit_yes_counts(self) -> None:
        self.assertTrue(self.ask(return_value="yes"))
        for reply in ("", "no", "y?"):
            self.assertFalse(self.ask(return_value=reply))
        self.assertFalse(self.ask(side_effect=EOFError))

    def test_status_shows_the_fault_reason_instead_of_no_response(self) -> None:
        cases = {"emergency stop": "WHITE: FAULT", "gateway timeout": "WHITE: NO RESPONSE"}
        for detail, expected in cases.items():
            hardware = mock.Mock()
            hardware.status.side_effect = MotionFault(f"WHITE STATUS failed: {detail}")
            out = io.StringIO()
            with (
                mock.patch.object(cli, "hardware_from_args", return_value=hardware),
                contextlib.redirect_stdout(out),
            ):
                self.assertEqual(cli.status_command(argparse.Namespace(arm="white")), 1)
            self.assertIn(expected, out.getvalue())
            self.assertIn(detail, out.getvalue())


if __name__ == "__main__":
    unittest.main()
