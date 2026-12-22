"""Whole games through the real arm firmware, from first move to a reset board."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import chess
import chess.pgn

from chess_robot.config import ArmId, RobotConfig
from chess_robot.game import GameManager
from chess_robot.hardware import DualArmHardware, MotionFault
from chess_robot.inventory import PhysicalInventory
from chess_robot.protocol import Action
from tests.firmware_sim import (
    COMPILER,
    ESTOP,
    PUCK_MM,
    FirmwareTransport,
    SimulatedArm,
    Table,
    TableCamera,
    compile_arm,
)

# En passant, a capturing promotion, castling on both sides, and checkmate.
GAME = (
    "e2e4 g8f6 e4e5 d7d5 e5d6 g7g6 d6c7 f8g7 c7b8q e8g8 g1f3 a8b8 f1c4 b7b5 e1g1 b5c4 "
    "f3g5 h7h6 d1h5 g6h5 g5f3 d8d2 f3d2 c8h3 d2e4 f8d8 f1d1 d8d1"
).split()


class Script:
    name = "Script"

    def __init__(self, moves: list[str], blocked: list[str]) -> None:
        self.moves, self.blocked = moves, blocked

    def choose_move(self, board, excluded=()):
        if excluded:
            self.blocked.append(board.fen())
            raise AssertionError(f"{board.peek()} then {excluded}: scripted move was blocked")
        return chess.Move.from_uci(self.moves[board.ply()])

    def close(self) -> None:
        pass


@unittest.skipUnless(COMPILER, "needs a C++ compiler")
class FullGameOnFirmwareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.build = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.build.cleanup)
        cls.binaries = {arm: compile_arm(arm, cls.build.name) for arm in ArmId}

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.config = RobotConfig(journal_path=self.tmp / "journal.jsonl")
        self.table = Table(self.config)
        self.arms = {
            arm: SimulatedArm(arm, self.binaries[arm], self.table, self.config) for arm in ArmId
        }
        for arm in self.arms.values():
            self.addCleanup(arm.close)
        self.transport = FirmwareTransport(self.arms)
        self.blocked: list[str] = []

    def manager(self, moves: list[str]) -> GameManager:
        manager = GameManager(
            config=self.config,
            hardware=DualArmHardware(
                self.config, transport=self.transport, confirm_at_rest=lambda arm: True
            ),
            vision=TableCamera(self.table),
            use_random_players=True,
            state_path=self.tmp / "state.json",
            pgn_path=self.tmp / "games.pgn",
        )
        manager.players = (Script(moves, self.blocked), Script(moves, self.blocked))
        return manager

    def assert_table(self, inventory: PhysicalInventory) -> None:
        self.assertLess(self.table.worst_error_mm(inventory), 2.0)
        self.assertGreater(self.table.closest_mm, PUCK_MM)
        for arm in self.arms.values():
            self.assertGreater(arm.closest_links_mm, -0.5)

    def test_game_with_every_special_move_then_reset(self) -> None:
        manager = self.manager(GAME)
        manager.initialize()
        self.assertEqual(manager.play_game(vary_opening=False), "0-1")
        self.assertEqual(manager.game_end.reason, "checkmate")
        self.assert_table(manager.inventory)
        manager.reset_board()
        self.assert_table(PhysicalInventory())

        with (self.tmp / "games.pgn").open(encoding="utf-8") as handle:
            game = chess.pgn.read_game(handle)
            self.assertIsNone(chess.pgn.read_game(handle))
        self.assertEqual([m.uci() for m in game.mainline_moves()], GAME)
        self.assertEqual(game.headers["Result"], "0-1")
        self.assertEqual(game.headers["Termination"], "checkmate")

    def test_missed_pickup_and_lost_reply_do_not_disturb_the_game(self) -> None:
        manager = self.manager(GAME)
        manager.initialize()
        self.arms[ArmId.WHITE].misses = 2
        self.transport.lose_replies = 1
        manager.play_game(vary_opening=False, max_plies=2)
        self.assert_table(manager.inventory)

    def test_dropped_piece_is_noticed_before_the_magnet_lets_go(self) -> None:
        manager = self.manager(GAME)
        manager.initialize()
        self.arms[ArmId.WHITE].let_go_when_moving = True
        with self.assertRaisesRegex(MotionFault, "dropped the piece between board:e2"):
            manager.play_game(vary_opening=False)

    def stop_during(self, manager: GameManager, transfer: int, resume: bool = False) -> None:
        """Press the emergency stop while the given transfer is carrying a piece."""
        seen = [0]
        real = DualArmHardware.transfer

        def counted(hardware, *args, **kwargs):
            seen[0] += 1
            return real(hardware, *args, **kwargs)

        def press(command):
            if seen[0] == transfer and command.action is Action.EXECUTE_TRAJECTORY:
                if self.arms[command.arm].held:
                    for arm in self.arms.values():
                        arm.play(f"pin {ESTOP} 1")

        self.transport.before_step = press
        with mock.patch.object(DualArmHardware, "transfer", counted):
            with self.assertRaisesRegex(MotionFault, "emergency stop"):
                manager.run_endless(pause_s=0, games=1, resume=resume)
        self.transport.before_step = lambda command: None

    def operator_recovers(self, manager: GameManager) -> None:
        """Release the button and put the pieces where the program said they belong."""
        for arm in self.arms.values():
            arm.play(f"pin {ESTOP} 0", "run 50")
        self.table.place(manager.inventory)

    def test_emergency_stop_during_a_game_and_during_the_reset(self) -> None:
        moves = "f2f3 e7e5 g2g4 d8h4".split()
        first = self.manager(moves)
        with mock.patch.object(first, "play_opening"):
            self.stop_during(first, transfer=3)
        self.assertEqual(first.board.ply(), 2)
        self.operator_recovers(first)

        second = self.manager(moves)
        self.stop_during(second, transfer=4, resume=True)  # two moves, then the reset
        self.assertTrue(second.resetting)
        self.assertEqual(second.games_finished, 1)
        self.assertIn("P", second.describe_position())
        self.operator_recovers(second)

        third = self.manager(moves)
        third.run_endless(pause_s=0, resume=True, games=0)
        self.assertEqual(third.game_number, 1)
        self.assert_table(PhysicalInventory())
        self.assertEqual((self.tmp / "games.pgn").read_text().count('[Event "'), 1)


if __name__ == "__main__":
    unittest.main()
