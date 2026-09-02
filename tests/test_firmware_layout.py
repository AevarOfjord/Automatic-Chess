from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIRMWARE = ROOT / "firmware"


class FirmwareLayoutTests(unittest.TestCase):
    def test_sketches_live_in_separate_folders(self) -> None:
        self.assertTrue((FIRMWARE / "esp32_gateway" / "esp32_gateway.ino").is_file())
        self.assertTrue((FIRMWARE / "esp32_arm_receiver" / "esp32_arm_receiver.ino").is_file())
        self.assertFalse((FIRMWARE / "esp32_gateway.ino").exists())
        self.assertFalse((FIRMWARE / "esp32_arm_receiver.ino").exists())

    def test_robot_ids_copies_match_canonical_header(self) -> None:
        canonical = (FIRMWARE / "robot_ids.h").read_text(encoding="utf-8")
        for sketch in ("esp32_gateway", "esp32_arm_receiver"):
            copy = (FIRMWARE / sketch / "robot_ids.h").read_text(encoding="utf-8")
            self.assertEqual(copy, canonical, f"{sketch}/robot_ids.h drifted from firmware/robot_ids.h")

    def test_arm_firmware_has_watchdog_and_servo_enable(self) -> None:
        source = (FIRMWARE / "esp32_arm_receiver" / "esp32_arm_receiver.ino").read_text(encoding="utf-8")
        self.assertIn("SERVO_ENABLE_PIN", source)
        self.assertIn("MOTION_WATCHDOG_MS", source)
        self.assertIn("setServoRail(false)", source)
        self.assertIn("attachServosIfNeeded", source)
