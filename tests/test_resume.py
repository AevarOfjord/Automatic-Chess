from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import chess
import chess.engine
import numpy as np

from chess_robot.config import ArmId, RobotConfig
from chess_robot.game import DEFAULT_PROFILES, GameManager, StockfishPlayer
from chess_robot.hardware import DualArmHardware, MotionFault
from chess_robot.protocol import Action, ArmCommand, ArmResponse, Status
from chess_robot.transport import MockGatewayTransport
from chess_robot.vision import BoardVision


class LostReplyTransport(MockGatewayTransport):
    """The arm executes the command, but its first DONE reply never arrives."""

    lost = False

    def exchange(self, command: ArmCommand, timeout_s: float) -> ArmResponse:
        response = super().exchange(command, timeout_s)
        if command.action is Action.EXECUTE_TRAJECTORY and not self.lost:
            self.lost = True
            return ArmResponse(command.command_id, command.arm, Status.FAULT, "gateway timeout")
        return response


class ReportingTransport(MockGatewayTransport):
    homed = True

    def exchange(self, command: ArmCommand, timeout_s: float) -> ArmResponse:
        if command.action is Action.STATUS:
            telemetry = {"deg": [-20.0, 30.0, 90.0], "homed": self.homed}
            return ArmResponse(command.command_id, command.arm, Status.DONE, telemetry=telemetry)
        return super().exchange(command, timeout_s)


class HardwareTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.config = RobotConfig(journal_path=self.tmp / "j.jsonl")

    def test_lost_reply_does_not_repeat_the_move(self) -> None:
        transport = LostReplyTransport()
        hardware = DualArmHardware(self.config, transport=transport)
        hardware.home_all()
        hardware.transfer(ArmId.WHITE, "board:e2", "board:e4")
        self.assertTrue(transport.lost)
        moves = [c for c in transport.commands if c.action is Action.EXECUTE_TRAJECTORY]
        self.assertEqual(len(moves), 2)  # approach, carry

    def test_missing_arm_is_never_addressed(self) -> None:
        transport = MockGatewayTransport()
        hardware = DualArmHardware(
            self.config, transport=transport, installed_arms=(ArmId.WHITE,)
        )
        hardware.home_all()
        hardware.transfer(ArmId.WHITE, "board:e2", "board:e4")
        hardware.stop_all()
        self.assertEqual({c.arm for c in transport.commands}, {ArmId.WHITE})

    def test_jog_starts_from_the_reported_pose(self) -> None:
        transport = ReportingTransport()
        pose = DualArmHardware(self.config, transport=transport).jog_joint(
            ArmId.WHITE, "elbow", 5.0
        )
        self.assertEqual((pose.shoulder_deg, pose.elbow_deg, pose.wrist_deg), (-20.0, 35.0, 90.0))
        transport.homed = False
        with self.assertRaises(MotionFault):
            DualArmHardware(self.config, transport=transport).jog_joint(ArmId.WHITE, "elbow", 5.0)


class ResumeTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.state = self.tmp / "state.json"

    def _manager(self) -> GameManager:
        return GameManager(
            config=RobotConfig(journal_path=self.tmp / "j.jsonl"),
            use_random_players=True,
            seed=3,
            state_path=self.state,
        )

    def test_game_continues_after_restart(self) -> None:
        first = self._manager()
        first.initialize()
        for uci in ("e2e4", "d7d5", "e4d5"):
            first.execute_move(chess.Move.from_uci(uci))
        # The fault happens during the next move, so it must not be recorded.
        with mock.patch.object(first.hardware, "transfer", side_effect=MotionFault("estop")):
            with self.assertRaises(MotionFault):
                first.execute_move(chess.Move.from_uci("d8d5"))

        second = self._manager()
        second.load_state()
        self.assertEqual(second.board, first.board)
        self.assertEqual(second.board.move_stack, first.board.move_stack)
        self.assertEqual(second.inventory.locations, first.inventory.locations)
        self.assertIn("W1=P(black)", second.describe_position())
        second.initialize()
        second.play_game(max_plies=1, resume=True)
        self.assertEqual(second.board.ply(), 4)

    def test_promotion_survives_restart(self) -> None:
        first = self._manager()
        token = first.inventory.token_at("board:a2")
        assert token is not None
        first.inventory.set_logical_type(token.token_id, "Q")
        first.save_state()
        second = self._manager()
        second.load_state()
        self.assertEqual(second.inventory.tokens[token.token_id].logical_type, "Q")
        self.assertIn("The Q on a2 is a pawn piece.", second.describe_position())

    def test_run_refuses_a_table_that_does_not_match(self) -> None:
        manager = self._manager()
        manager.vision.set_mock_result_once(False)
        with self.assertRaisesRegex(RuntimeError, "does not match"):
            manager.run_endless()
        # An older saved game must survive a refused start.
        self.assertFalse(self.state.exists())
        with self.assertRaisesRegex(RuntimeError, "no interrupted game"):
            self._manager().load_state()

    def test_blocked_move_asks_the_engine_for_its_next_choice(self) -> None:
        manager = self._manager()
        asked: list[set[chess.Move]] = []
        choices = [chess.Move.from_uci("g1f3"), chess.Move.from_uci("d2d4")]

        class Player:
            def choose_move(self, board, excluded=()):
                asked.append(set(excluded))
                return choices[len(asked) - 1]

        manager.players = (Player(), Player())
        with mock.patch.object(manager, "plan_is_pathable", side_effect=[False, True]):
            self.assertEqual(manager.select_executable_move(), choices[1])
        self.assertEqual(asked, [set(), {choices[0]}])
        self.assertEqual(manager.last_skipped_moves, ["g1f3"])

    def test_engine_is_limited_to_the_remaining_moves(self) -> None:
        player = StockfishPlayer.__new__(StockfishPlayer)
        player.profile = DEFAULT_PROFILES[0]
        player.engine = mock.Mock()
        player.engine.play.return_value = chess.engine.PlayResult(chess.Move.from_uci("d2d4"), None)
        blocked = chess.Move.from_uci("g1f3")
        player.choose_move(chess.Board(), {blocked})
        roots = player.engine.play.call_args.kwargs["root_moves"]
        self.assertEqual(len(roots), 19)
        self.assertNotIn(blocked, roots)


class QueuedCamera:
    """Returns queued old frames before the current one, as real cameras do."""

    def __init__(self, stale: np.ndarray, current: np.ndarray, queued: int) -> None:
        self.stale, self.current, self.queued = stale, current, queued

    def _next(self) -> np.ndarray:
        if self.queued:
            self.queued -= 1
            return self.stale
        return self.current

    def grab(self) -> bool:
        self._next()
        return True

    def read(self) -> tuple[bool, np.ndarray]:
        return True, self._next()


class CameraTests(unittest.TestCase):
    def setUp(self) -> None:
        self.vision = BoardVision(camera_index=None, use_mock=False)
        self.vision.VERIFY_RETRY_S = 0.0
        self.vision.calibrate_from_corners([(0, 0), (799, 0), (799, 799), (0, 799)])
        # Chequered board in two colours.
        rows, cols = np.indices((800, 800)) // 100
        dark = (rows + cols) % 2 == 1
        self.empty = np.where(dark[..., None], (60, 110, 60), (200, 220, 220)).astype(np.uint8)
        self.vision.inject_frame(self.empty)
        self.vision.capture_empty_reference()

    def _with_puck(self, colour: tuple[int, int, int]) -> np.ndarray:
        frame = self.empty.copy()
        rows, cols = np.indices((800, 800))
        # e2: file index 4, display row 6; a 30 mm puck is 60 px wide.
        frame[(rows - 650) ** 2 + (cols - 450) ** 2 <= 30**2] = colour
        return frame

    def test_old_queued_frames_are_ignored(self) -> None:
        self.vision._injected_frame = None
        self.vision.cap = QueuedCamera(self.empty, self._with_puck((0, 0, 0)), queued=4)
        self.vision.VERIFY_ATTEMPTS = 1
        board = chess.Board.empty()
        board.set_piece_at(chess.E2, chess.Piece.from_symbol("P"))
        self.assertTrue(self.vision.verify_expected(board))

    def test_changed_light_is_not_a_piece(self) -> None:
        for gain in (0.6, 1.15):
            frame = np.clip(self._with_puck((10, 10, 10)) * gain, 0, 255).astype(np.uint8)
            self.vision.inject_frame(frame)
            self.assertEqual(self.vision.detect_occupancy(), {"e2"}, gain)

    def test_puck_with_the_same_grey_value_is_seen_by_colour(self) -> None:
        # The same grey level as the light squares' (200, 220, 220) but red-tinted.
        self.vision.inject_frame(self._with_puck((130, 220, 238)))
        self.assertEqual(self.vision.detect_occupancy(), {"e2"})


if __name__ == "__main__":
    unittest.main()
