from __future__ import annotations

import argparse
import contextlib
import io
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import chess
import chess.engine
import cv2
import numpy as np

from chess_robot import __main__ as cli
from chess_robot.config import ArmId, RobotConfig
from chess_robot.game import GameManager
from chess_robot.hardware import DualArmHardware, MotionFault
from chess_robot.players import DEFAULT_PROFILES, EngineUnavailable, StockfishPlayer, find_engine
from chess_robot.transport import MockGatewayTransport
from chess_robot.vision import BoardVision, VisionError


class TemporaryFolder(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.config = RobotConfig(journal_path=self.tmp / "j.jsonl")


class PickupTests(TemporaryFolder):
    def test_gives_up_after_the_configured_tries(self) -> None:
        transport = MockGatewayTransport()
        hardware = DualArmHardware(self.config, transport=transport)
        transport.misses = 3
        with self.assertRaisesRegex(MotionFault, "board:e2 in 3 tries"):
            hardware.transfer(ArmId.WHITE, "board:e2", "board:e4")
        self.assertFalse(transport.holding[ArmId.WHITE])

    def test_robot_without_a_sensor_does_not_ask_it(self) -> None:
        with mock.patch.dict(os.environ, {"CHESS_ROBOT_PICKUP_SENSOR": "0"}):
            config = RobotConfig.from_env(self.config)
        transport = MockGatewayTransport()
        transport.misses = 1
        DualArmHardware(config, transport=transport).transfer(
            ArmId.WHITE, "board:e2", "board:e4"
        )

    def test_piece_that_stays_on_the_magnet_is_reported(self) -> None:
        transport = MockGatewayTransport()
        real = transport.exchange

        def sticky(command, timeout_s):
            response = real(command, timeout_s)
            response.telemetry["pickup"] = True
            return response

        with mock.patch.object(transport, "exchange", sticky):
            with self.assertRaisesRegex(MotionFault, "still senses a piece at rest"):
                DualArmHardware(self.config, transport=transport).transfer(
                    ArmId.WHITE, "board:e2", "board:e4"
                )

    def test_speeds_the_watchdog_would_cut_off_are_refused(self) -> None:
        with self.assertRaises(ValueError):
            RobotConfig(carry_speed_dps=20)


class GameEndTests(TemporaryFolder):
    def test_position_without_a_playable_move_ends_the_game_not_the_run(self) -> None:
        manager = GameManager(
            config=self.config, use_random_players=True, seed=1, pgn_path=self.tmp / "g.pgn"
        )
        manager.initialize()
        with mock.patch.object(manager, "plan_is_pathable", return_value=False):
            self.assertEqual(manager.play_game(), "*")
        self.assertIn("cannot reach any legal move", str(manager.game_end))
        self.assertFalse(manager.faulted)
        manager.reset_board()


class EngineTests(TemporaryFolder):
    def test_crashed_engine_is_restarted_once(self) -> None:
        good = chess.engine.PlayResult(chess.Move.from_uci("e2e4"), None)
        dead = mock.Mock(**{"play.side_effect": chess.engine.EngineTerminatedError("gone")})
        fresh = mock.Mock(**{"play.return_value": good})
        with mock.patch("chess_robot.players.find_engine", return_value="sf"):
            with mock.patch.object(StockfishPlayer, "_start", side_effect=[dead, fresh]):
                player = StockfishPlayer(None, DEFAULT_PROFILES[0])
                self.assertEqual(player.choose_move(chess.Board()), good.move)
            with mock.patch.object(StockfishPlayer, "_start", side_effect=[dead, dead]):
                player = StockfishPlayer(None, DEFAULT_PROFILES[0])
                with self.assertRaises(EngineUnavailable):
                    player.choose_move(chess.Board())

    def test_engine_is_found_in_the_project_folder(self) -> None:
        program = self.tmp / ("stockfish.exe" if sys.platform == "win32" else "stockfish")
        program.write_text("")
        program.chmod(program.stat().st_mode | stat.S_IXUSR)
        with mock.patch("chess_robot.players.Path.cwd", return_value=self.tmp):
            with mock.patch.dict(os.environ, {"CHESS_ROBOT_ENGINE": ""}):
                self.assertEqual(find_engine(), str(program))
        with self.assertRaises(EngineUnavailable):
            find_engine(self.tmp / "missing")


class OrientationTests(unittest.TestCase):
    """The camera may stand on any side of the table."""

    SIZE = 800

    def picture(self, *squares: str) -> np.ndarray:
        # Uneven colours, so a reference that was not turned along would show up.
        ramp = np.linspace(120, 230, self.SIZE, dtype=np.uint8)
        frame = np.dstack([np.tile(ramp, (self.SIZE, 1))] * 3)
        for name in squares:
            square = chess.parse_square(name)
            x = chess.square_file(square) * 100 + 50
            y = (7 - chess.square_rank(square)) * 100 + 50
            cv2.circle(frame, (x, y), 30, (20, 20, 20), -1)
        return frame

    def test_any_quarter_turn_is_corrected(self) -> None:
        edge = self.SIZE - 1
        for turns in range(4):
            vision = BoardVision(camera_index=None, use_mock=False)
            vision.calibrate_from_corners([(0, 0), (edge, 0), (edge, edge), (0, edge)])
            vision.inject_frame(np.rot90(self.picture(), turns).copy())
            vision.capture_empty_reference()
            vision.inject_frame(np.rot90(self.picture("a1"), turns).copy())
            self.assertEqual(vision.orient_to_a1(), turns * 90)
            vision.inject_frame(np.rot90(self.picture("e2", "h7"), turns).copy())
            self.assertEqual(vision.detect_occupancy(), {"e2", "h7"})

    def test_mirrored_corners_are_refused(self) -> None:
        with self.assertRaisesRegex(VisionError, "wrong order"):
            BoardVision(camera_index=None, use_mock=False).calibrate_from_corners(
                [(0, 0), (0, 799), (799, 799), (799, 0)]
            )

    def test_a_wrong_piece_does_not_change_the_calibration(self) -> None:
        vision = BoardVision(camera_index=None, use_mock=False)
        vision.calibrate_from_corners([(0, 0), (799, 0), (799, 799), (0, 799)])
        vision.inject_frame(self.picture())
        vision.capture_empty_reference()
        vision.inject_frame(self.picture("e4"))
        with self.assertRaisesRegex(VisionError, "saw: e4"):
            vision.orient_to_a1()


class RunCommandTests(TemporaryFolder):
    """`run` with mock arms: the operator loop around a fault."""

    def run_with(self, answers: list[str], fault_at: int, games: int = 1) -> tuple[int, str, list]:
        managers: list[GameManager] = []

        def build(args, mock):
            manager = GameManager(
                config=self.config,
                use_random_players=True,
                seed=5,
                state_path=self.tmp / "state.json",
                pgn_path=self.tmp / "games.pgn",
            )
            real, count = manager.hardware.transfer, [0]

            def transfer(*a, **k):
                count[0] += 1
                if not managers[1:] and count[0] == fault_at:
                    raise MotionFault("emergency stop")
                return real(*a, **k)

            manager.hardware.transfer = transfer
            real_play = manager.play_game
            manager.play_game = lambda **k: real_play(max_plies=3, **k)
            managers.append(manager)
            return manager

        args = argparse.Namespace(resume=False, games=games, pause=0)
        output = io.StringIO()
        with (
            mock.patch.object(cli, "manager_from_args", build),
            mock.patch("builtins.input", side_effect=answers),
            contextlib.redirect_stdout(output),
        ):
            code = cli.run_command(args)
        return code, output.getvalue(), managers

    def test_operator_fixes_the_table_and_the_game_goes_on(self) -> None:
        code, output, managers = self.run_with([""], fault_at=6)
        self.assertEqual(code, 0)
        self.assertEqual(len(managers), 2)
        self.assertIn("Put the pieces back like this", output)
        self.assertEqual(managers[1].game_number, 1)
        self.assertEqual((self.tmp / "games.pgn").read_text().count('[Event "'), 1)

    def test_fault_in_the_last_reset_still_finishes_the_reset(self) -> None:
        code, output, managers = self.run_with([""], fault_at=9)
        self.assertEqual(code, 0)
        self.assertIn("resetting the board", output)
        self.assertEqual(managers[1].games_finished, 0)
        self.assertEqual(managers[1].board, chess.Board())

    def test_operator_can_stop_and_is_told_how_to_continue(self) -> None:
        code, output, managers = self.run_with(["q"], fault_at=6)
        self.assertEqual((code, len(managers)), (1, 1))
        self.assertIn("run --resume", output)


if __name__ == "__main__":
    unittest.main()
