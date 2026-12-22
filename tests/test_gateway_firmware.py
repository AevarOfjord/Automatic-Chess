"""The real gateway sketch, compiled for the PC with stub libraries."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest

from chess_robot.config import ArmId
from chess_robot.protocol import Action, ArmCommand, ArmResponse, Status
from tests.firmware_sim import COMPILER, HOST


@unittest.skipUnless(COMPILER, "needs a C++ compiler")
class GatewayFirmwareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.binary = os.path.join(cls.tmp.name, "gateway_host")
        subprocess.run(
            [COMPILER, "-std=c++17", "-I", str(HOST), str(HOST / "gateway_host.cpp"),
             "-o", cls.binary],
            check=True, capture_output=True, text=True,
        )

    def run_gateway(self, losses: int) -> tuple[ArmCommand, list[str], list[ArmResponse]]:
        command = ArmCommand(ArmId.BLACK, Action.STATUS)
        output = subprocess.run(
            [self.binary, str(losses), command.to_wire().decode().strip()],
            capture_output=True, text=True, check=True, timeout=10,
        ).stdout.splitlines()
        self.assertTrue(any(line.startswith("GATEWAY_MAC {0x24,") for line in output))
        packets = [line.split(" ", 2)[2] for line in output if " status {" in line]
        answers = [
            ArmResponse.from_wire(line)
            for line in output
            if line.startswith("{") and command.command_id in line
        ]
        return command, packets, answers

    def test_lost_packets_are_repeated_unchanged(self) -> None:
        command, packets, answers = self.run_gateway(losses=3)
        self.assertEqual([json.loads(p) for p in packets], [json.loads(command.to_wire())] * 4)
        self.assertEqual(answers, [])

    def test_unreachable_arm_is_reported_as_a_repeatable_timeout(self) -> None:
        _, packets, answers = self.run_gateway(losses=999)
        self.assertEqual(len(packets), 10)
        (answer,) = answers
        self.assertIs(answer.status, Status.FAULT)
        self.assertIs(answer.arm, ArmId.BLACK)
        self.assertIn("timeout", answer.detail)


if __name__ == "__main__":
    unittest.main()
