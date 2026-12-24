"""Chess moves, trays, board resets and stopped games on the lifting robot."""

import argparse
import random
import tempfile
import unittest
from pathlib import Path

import chess
import chess.pgn

from chess_robot.players import RandomPlayer
from lifting_robot.__main__ import Session, main, play
from lifting_robot.game import Game
from lifting_robot.geometry import Side, reaches
from lifting_robot.pieces import PieceSet, plan_move, plan_reset
from lifting_robot.robot import Fault, Robot
from lifting_robot.simulation import SimClock, Table, true_calibration


class PaperRobot:
    """Checks every carry against a table of its own, without simulating motion."""

    def __init__(self) -> None:
        self.table = {place: name for name, place in PieceSet().places.items()}
        self.fail_after: int | None = None
        self.carries = 0

    def carry(self, side: Side, source: str, destination: str) -> None:
        if self.fail_after is not None:
            self.fail_after -= 1
            if self.fail_after < 0:
                self.fail_after = None
                raise Fault("something happened")
        assert reaches(side, source) and reaches(side, destination)
        assert destination not in self.table, f"{destination} is taken"
        self.table[destination] = self.table.pop(source)
        self.carries += 1

    def rest(self) -> None:
        pass


class Scripted:
    name = "Script"

    def __init__(self, moves: str) -> None:
        self.moves = [chess.Move.from_uci(uci) for uci in moves.split()]

    def choose_move(self, board: chess.Board, excluded=()) -> chess.Move:
        return self.moves[board.ply()]

    def close(self) -> None:
        pass


def quiet(text: str) -> None:
    pass


class GameTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def game(self, robot, moves: str | None = None, seed: int = 0) -> Game:
        players = (Scripted(moves), Scripted(moves)) if moves else (RandomPlayer(seed), RandomPlayer(seed + 1))
        return Game(robot, players, self.folder / "game.json", self.folder / "games.pgn", quiet)

    def run_moves(self, moves: str) -> tuple[Game, PaperRobot]:
        robot = PaperRobot()
        game = self.game(robot, moves)
        game.play(max_moves=len(moves.split()))
        self.assertEqual(robot.table, {place: name for name, place in game.pieces.places.items()})
        return game, robot

    def test_whole_random_games_and_resets(self) -> None:
        promotions = 0
        for seed in range(12):
            robot = PaperRobot()
            game = self.game(robot, seed=seed)
            game.play()
            promotions += sum(move.promotion is not None for move in game.board.move_stack)
            game.reset()
            self.assertEqual(game.pieces.board().piece_map(), chess.Board().piece_map())
            self.assertEqual({p for p in robot.table if ":" in p}, {"ivory:0", "red:0"})
        self.assertGreater(promotions, 5)

    def test_resets_from_any_mess(self) -> None:
        rng = random.Random(4)
        spots = [f + r for f in "abcdefgh" for r in "12345678"] + [f"{s.value}:{i}" for s in Side for i in range(16)]
        for _ in range(150):
            pieces = PieceSet()
            pieces.places = dict(zip(pieces.places, rng.sample(spots, 34)))
            count = 0
            for carry in plan_reset(pieces):
                self.assertTrue(reaches(carry.side, carry.source) and reaches(carry.side, carry.destination))
                pieces.move(carry.piece, carry.destination)
                count += 1
            pieces.check(chess.Board())
            self.assertLess(count, 80)

    def test_castling_and_en_passant(self) -> None:
        game, robot = self.run_moves("e2e4 a7a6 e4e5 d7d5 e5d6 b8c6 g1f3 c8e6 f1e2 d8d7 e1g1 e8c8")
        self.assertEqual(robot.table["ivory:1"], "red-P-d7")
        self.assertEqual((robot.table["f1"], robot.table["d8"]), ("ivory-R-h1", "red-R-a8"))

    def test_promotion_uses_the_spare_then_a_captured_queen_then_a_pawn(self) -> None:
        # Ivory promotes on b8 by capture and gets its spare queen.
        first = "a2a4 b7b5 a4b5 a7a6 b5a6 c8b7 a6b7 g8f6 b7a8q"
        game, robot = self.run_moves(first)
        self.assertEqual(robot.table["a8"], "ivory-Q-spare")
        self.assertEqual(robot.table["ivory:0"], "ivory-P-a2")

        # Without a spare in reach the red arm fetches the captured queen from its own trays.
        board = chess.Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
        pieces = PieceSet()
        keep = {"ivory-K-e1": "e1", "red-K-e8": "e8", "ivory-P-a2": "a7"}
        pieces.places = keep | {"ivory-Q-spare": "red:5", "ivory-Q-d1": "red:2"}
        move = chess.Move.from_uci("a7a8q")
        carries, after = plan_move(board, pieces, move)
        self.assertEqual({carry.side for carry in carries}, {Side.RED})
        self.assertEqual((after.places["ivory-Q-d1"], after.places["ivory-P-a2"]), ("a8", "red:2"))

        # With no queen at all the pawn stays and plays as one.
        pieces.places = dict(keep)
        carries, after = plan_move(board, pieces, move)
        self.assertEqual(len(carries), 1)
        self.assertEqual(after.pieces["ivory-P-a2"].plays_as, "Q")
        self.assertIn("plays as a queen", after.describe())

    def test_a_stop_at_any_carry_can_be_resumed(self) -> None:
        moves = "a2a4 b7b5 a4b5 a7a6 b5a6 c8b7 a6b7 g8f6 b7a8q"
        whole, full = self.run_moves(moves)
        for stop in range(full.carries):
            robot = PaperRobot()
            robot.fail_after = stop
            game = self.game(robot, moves)
            with self.assertRaises(Fault):
                game.play(max_moves=9)
            again = self.game(robot, moves)
            again.load()
            self.assertIn("was on its way", again.describe())
            again.play(max_moves=9)
            self.assertEqual(again.board, whole.board)
            self.assertEqual(robot.table, full.table)

            robot.fail_after = 3
            with self.assertRaises(Fault):
                again.reset()
            again = self.game(robot, moves)
            again.load()
            self.assertTrue(again.resetting)
            again.run(games=1)
            again.pieces.check(chess.Board())
            self.assertEqual(again.number, 1)

    def test_finished_game_is_written_once(self) -> None:
        moves = "f2f3 e7e5 g2g4 d8h4"
        game, robot = self.run_moves(moves)
        again = self.game(robot, moves)
        again.load()
        again.play()
        with (self.folder / "games.pgn").open() as handle:
            saved = chess.pgn.read_game(handle)
            assert saved is not None
            self.assertEqual(saved.headers["Result"], "0-1")
            self.assertIsNone(chess.pgn.read_game(handle))

    def test_simulated_arms_play_and_reset(self) -> None:
        """Real motion: captures, a promotion and the way back, on the pretend table."""
        moves = "a2a4 b7b5 a4b5 a7a6 b5a6 c8b7 a6b7 g8f6 b7a8q"
        table, clock = Table(places=list(PieceSet().places.values())), SimClock()
        clock.tables.append(table)
        robot = Robot(table.buses(), true_calibration(table), clock=clock)
        robot.start()
        game = self.game(robot, moves)
        game.run(games=1, max_moves=9)
        for place in PieceSet().places.values():
            self.assertIsNotNone(table.standing(place), place)
        self.assertEqual(len(table.pieces), 34)

    def test_stop_button_in_a_game_then_on_with_it(self) -> None:
        args = argparse.Namespace(mock=True, speed=1.0, games=None, max_moves=2)
        session = Session(args, tuple(Side), list(PieceSet().places.values()))
        table, robot = session.table, session.robot
        assert table is not None
        table.dropped_on_purpose = True
        session.mock = False  # so that it recovers, with this person beside it
        game = self.game(robot, "e2e4 e7e5")
        asked: list[str] = []
        real_carry = robot.carry
        stops = [0]

        def carry(side: Side, source: str, destination: str) -> None:
            stops[0] += 1
            if stops[0] == 2:
                table.press_stop()
            real_carry(side, source, destination)

        def person(question: str) -> str:
            asked.append(question)
            if "go limp" in question:
                table.release_stop()
            return "go"

        robot.carry = carry  # type: ignore[method-assign]
        session.asker = person
        args.games = 1
        self.assertEqual(play(session, game, args), 0)
        self.assertEqual(stops[0], 5)  # e2e4, the stopped e7e5, e7e5 again, and two to reset
        self.assertEqual(len(asked), 3)
        self.assertEqual(table.standing("e2"), "e2")

    def test_command_line_on_simulated_arms(self) -> None:
        self.assertEqual(main(["carry", "--mock", "--arm", "red", "e7", "red:3"]), 0)
        self.assertEqual(main(["reach", "--mock", "--arm", "ivory", "a8", "ivory:15"]), 0)
        self.assertEqual(main(["carry", "--mock", "--arm", "red", "e7", "ivory:3"]), 1)


if __name__ == "__main__":
    unittest.main()
