from __future__ import annotations

import json
import os
import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import chess
import chess.pgn

from .config import ArmId, RobotConfig
from .hardware import DualArmHardware, MotionFault
from .inventory import PhysicalInventory, dead_label
from .logging_config import get_logger
from .planning import ChessMovePlanner, MovePlan, ResetPlanner, with_capable_arms
from .players import DEFAULT_PROFILES, EngineProfile, Player, RandomPlayer, StockfishPlayer
from .trajectory import PuckTrajectoryPlanner, TrajectoryPlanningError
from .vision import BoardVision

log = get_logger("game")

OPENING_LINES = (
    ("e2e4", "e7e5", "g1f3", "b8c6"),
    ("d2d4", "d7d5", "c2c4", "e7e6"),
    ("c2c4", "e7e5", "b1c3", "g8f6"),
    ("g1f3", "d7d5", "g2g3", "g8f6"),
)


@dataclass(frozen=True)
class GameEnd:
    """How a game finished. ``result`` is ``*`` when it has no chess result."""

    result: str
    reason: str

    def __str__(self) -> str:
        return f"{self.result} ({self.reason})"


class GameManager:
    def __init__(
        self,
        *,
        config: RobotConfig | None = None,
        hardware: DualArmHardware | None = None,
        vision: BoardVision | None = None,
        use_mock_hardware: bool = True,
        use_random_players: bool = False,
        engine_path: str | Path | None = None,
        profiles: tuple[EngineProfile, EngineProfile] = DEFAULT_PROFILES,
        seed: int | None = None,
        render_callback: Callable[[chess.Board], None] | None = None,
        allow_force_path: bool = False,
        state_path: Path | None = None,
        pgn_path: Path | None = None,
        confirm_at_rest: Callable[[ArmId], bool] | None = None,
    ) -> None:
        self.config = config or RobotConfig()
        # Players first: a missing engine must not leave a serial port open.
        if use_random_players:
            self.players: tuple[Player, Player] = (
                RandomPlayer(seed),
                RandomPlayer(None if seed is None else seed + 1),
            )
        else:
            self.players = (
                StockfishPlayer(engine_path, profiles[0]),
                StockfishPlayer(engine_path, profiles[1]),
            )
        try:
            self.hardware = hardware or DualArmHardware(
                self.config,
                use_mock=use_mock_hardware,
                allow_force_path=allow_force_path,
                confirm_at_rest=confirm_at_rest,
            )
        except Exception:
            for player in self.players:
                player.close()
            raise
        self.vision = vision or BoardVision(use_mock=use_mock_hardware)
        self.inventory = PhysicalInventory()
        self.board = chess.Board()
        self.move_planner = ChessMovePlanner()
        self.reset_planner = ResetPlanner()
        self.path_planner = PuckTrajectoryPlanner(self.config)
        self.render_callback = render_callback
        self.random = random.Random(seed)
        self.game_number = 0
        self.state_path = state_path
        self.pgn_path = pgn_path
        self.resetting = False
        self.table_confirmed = False
        self.faulted = False
        self.last_fault = ""
        self.last_blocked_skips = 0
        self.last_skipped_moves: list[str] = []
        self.total_blocked_skips = 0
        self.game_end: GameEnd | None = None
        self.games_finished = 0
        self.interrupted = False
        # True once the finished game is in the PGN file, so a restart cannot add it twice.
        self.recorded = False

    def initialize(self, home: bool = True) -> None:
        if home:
            self.hardware.home_all()
        if not self.vision.use_mock and self.vision.homography is None:
            raise RuntimeError("load or perform camera calibration before starting hardware play")

    def _player_for_turn(self) -> Player:
        # Profiles swap colors every game.
        white_index = self.game_number % 2
        return self.players[white_index if self.board.turn is chess.WHITE else 1 - white_index]

    def plan_is_pathable(self, plan: MovePlan) -> bool:
        """Return True if every transfer has a clear route the arm can actually follow."""

        try:
            with_capable_arms(plan, self.inventory, self.path_planner)
        except TrajectoryPlanningError as exc:
            log.debug("plan not executable: %s", exc)
            return False
        return True

    def select_executable_move(self, preferred: chess.Move | None = None) -> chess.Move:
        """Prefer the engine/random move; fall back when planar path is blocked.

        Fixed-height magnets cannot jump like knights in chess notation.  When
        the preferred legal move has no collision-free XY route, ask the same
        player for its next choice, so a blocked move costs as little playing
        strength as possible.
        """

        player = self._player_for_turn()
        skipped: list[str] = []
        rejected: set[chess.Move] = set()
        legal_count = self.board.legal_moves.count()
        while len(rejected) < legal_count:
            if preferred is not None and preferred not in rejected:
                move = preferred
            else:
                move = player.choose_move(self.board, rejected)
            rejected.add(move)
            try:
                plan = self.move_planner.plan(self.board, self.inventory, move)
            except ValueError:
                continue
            if self.plan_is_pathable(plan):
                self.last_blocked_skips = len(skipped)
                self.last_skipped_moves = skipped
                self.total_blocked_skips += len(skipped)
                if skipped:
                    log.info(
                        "skipped %s blocked planar move(s) [%s]; playing %s",
                        len(skipped),
                        ",".join(skipped[:8]),
                        move.uci(),
                    )
                return move
            skipped.append(move.uci())
        self.last_blocked_skips = len(skipped)
        self.last_skipped_moves = skipped
        raise TrajectoryPlanningError(
            f"no legal move has a collision-free puck path ({len(skipped)} candidates tried)"
        )

    def expected_position(self) -> chess.Board:
        """What should be on the board now, also halfway through a board reset."""
        if not self.resetting:
            return self.board
        board = chess.Board(None)
        for token in self.inventory.tokens.values():
            location = self.inventory.location_of(token.token_id)
            if location.startswith("board:"):
                board.set_piece_at(
                    chess.parse_square(location.split(":")[1]),
                    chess.Piece(
                        chess.PIECE_SYMBOLS.index(token.effective_type.lower()),
                        token.color is ArmId.WHITE,
                    ),
                )
        return board

    def execute_plan(self, plan: MovePlan) -> None:
        physical_state = self.inventory.clone()
        try:
            for transfer in plan.transfers:
                self.hardware.transfer(
                    transfer.arm,
                    transfer.source,
                    transfer.destination,
                    inventory=physical_state,
                    token_id=transfer.token_id,
                )
                physical_state.move(transfer.token_id, transfer.destination)
                if self.resetting:
                    # A reset is dozens of independent slides. Keep each one, so a
                    # stop in the middle can continue instead of starting over.
                    self.inventory = physical_state.clone()
                    self.save_state()
            self.hardware.park_all()
        except MotionFault as exc:
            self._fault(str(exc))
            raise
        if not self.vision.verify_expected(plan.expected_board, plan.resulting_inventory):
            message = (
                f"camera mismatch; missing={sorted(self.vision.last_missing)}, "
                f"extra={sorted(self.vision.last_extra)}"
            )
            self._fault(message)
            raise RuntimeError(message)
        self.inventory = plan.resulting_inventory
        self.board = plan.expected_board
        self.save_state()
        if self.render_callback:
            self.render_callback(self.board.copy())

    def execute_move(self, move: chess.Move) -> None:
        if self.faulted:
            raise RuntimeError(f"system is faulted: {self.last_fault}")
        plan = self.move_planner.plan(self.board, self.inventory, move)
        self.execute_plan(self._assign_arms(plan))

    def _assign_arms(self, plan: MovePlan) -> MovePlan:
        try:
            return with_capable_arms(plan, self.inventory, self.path_planner)
        except TrajectoryPlanningError:
            return plan  # The arm reports why it cannot, or --force-path allows it.

    def play_opening(self) -> tuple[str, ...]:
        line = self.random.choice(OPENING_LINES)
        played: list[str] = []
        for uci in line:
            move = chess.Move.from_uci(uci)
            if move not in self.board.legal_moves:
                break
            plan = self.move_planner.plan(self.board, self.inventory, move)
            if not self.plan_is_pathable(plan):
                log.info("opening move %s has no planar path; ending book line", uci)
                break
            self.execute_plan(self._assign_arms(plan))
            played.append(uci)
        return tuple(played)

    def save_state(self) -> None:
        """Record the last position the camera confirmed, so a restart can continue."""
        if self.state_path is None:
            return
        data = {
            "game_number": self.game_number,
            "resetting": self.resetting,
            "recorded": self.recorded,
            "moves": [move.uci() for move in self.board.move_stack],
            "locations": self.inventory.locations,
            "promoted": {
                token.token_id: token.logical_type
                for token in self.inventory.tokens.values()
                if token.logical_type is not None
            },
        }
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        # Replace in one step: a crash while writing must not destroy the old state.
        temporary = self.state_path.with_name(self.state_path.name + ".tmp")
        temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(temporary, self.state_path)

    def load_state(self) -> None:
        """Restore the last confirmed position written by :meth:`save_state`."""
        if self.state_path is None:
            raise RuntimeError("no state file configured")
        if not self.state_path.exists():
            raise RuntimeError("no interrupted game is saved; start without --resume")
        data = json.loads(self.state_path.read_text(encoding="utf-8"))
        board = chess.Board()
        for uci in data["moves"]:
            board.push_uci(uci)
        inventory = PhysicalInventory()
        if set(data["locations"]) != set(inventory.tokens):
            raise RuntimeError(f"{self.state_path} does not list the 32 pieces of this set")
        inventory.locations = dict(data["locations"])
        for token_id, logical_type in data["promoted"].items():
            inventory.set_logical_type(token_id, logical_type)
        resetting = bool(data.get("resetting", False))
        if not resetting:
            inventory.assert_matches(board)
        self.resetting = resetting
        self.recorded = bool(data.get("recorded", False))
        self.board = board
        self.inventory = inventory
        self.game_number = int(data["game_number"])

    def describe_position(self) -> str:
        """Where every physical piece belongs, for an operator restoring the table."""
        lines = [str(self.expected_position()), ""]
        for arm in ArmId:
            slots = [
                f"{dead_label(arm, index)}={self.inventory.tokens[token].piece_type}"
                f"({self.inventory.tokens[token].color.value.lower()})"
                for index, token in enumerate(self.inventory.dead_rack_contents(arm))
                if token is not None
            ]
            lines.append(f"{arm.value} rack: {', '.join(slots) or 'empty'}")
        for token in self.inventory.tokens.values():
            if token.logical_type is not None:
                square = self.inventory.location_of(token.token_id).split(":")[-1]
                lines.append(f"The {token.logical_type} on {square} is a pawn piece.")
        return "\n".join(lines)

    def play_game(
        self,
        vary_opening: bool = True,
        max_plies: int | None = None,
        resume: bool = False,
    ) -> str:
        if resume:
            vary_opening = False
        elif self.board != chess.Board():
            self.reset_board()
        self.total_blocked_skips = 0
        self.last_blocked_skips = 0
        self.last_skipped_moves = []
        if vary_opening:
            self.play_opening()
        plies = 0
        self.game_end = None
        while (outcome := self.board.outcome(claim_draw=True)) is None:
            if max_plies is not None and plies >= max_plies:
                return self._finish("*", "stopped at the move limit")
            try:
                move = self.select_executable_move()
            except TrajectoryPlanningError as exc:
                # Every legal move is walled in for a magnet that cannot lift. The pieces
                # are where they should be, so this ends the game, not the robot.
                log.warning("%s", exc)
                return self._finish("*", "the arms cannot reach any legal move")
            if self.last_blocked_skips:
                log.info(
                    "ply %s: skipped %s blocked XY move(s)",
                    plies + 1,
                    self.last_blocked_skips,
                )
            self.execute_move(move)
            plies += 1
        return self._finish(
            outcome.result(), outcome.termination.name.replace("_", " ").lower()
        )

    def _finish(self, result: str, reason: str) -> str:
        self.game_end = GameEnd(result, reason)
        if self.pgn_path is not None and not self.recorded:
            game = chess.pgn.Game.from_board(self.board)
            white = self.game_number % 2
            game.headers.update(
                {
                    "Event": "Dual-arm chess robot",
                    "Site": "?",
                    "Date": time.strftime("%Y.%m.%d"),
                    "Round": str(self.game_number + 1),
                    "White": getattr(self.players[white], "name", "?"),
                    "Black": getattr(self.players[1 - white], "name", "?"),
                    "Result": result,
                    "Termination": reason,
                }
            )
            self.pgn_path.parent.mkdir(parents=True, exist_ok=True)
            with self.pgn_path.open("a", encoding="utf-8") as handle:
                print(game, file=handle, end="\n\n")
            self.recorded = True
            self.save_state()
        return result

    def reset_board(self) -> None:
        """Put every piece back on its starting square; safe to call again after a stop."""
        self.resetting = True
        self.execute_plan(self.reset_planner.plan_pathable(self.inventory, self.path_planner))
        self.resetting = False
        self.recorded = False
        self.save_state()

    def _prepare_next_game(self) -> None:
        self.reset_board()
        self.game_number += 1
        self.save_state()

    def run_endless(
        self, pause_s: float = 2.0, resume: bool = False, games: int | None = None
    ) -> None:
        """Play, reset and play again until ``games`` are done or someone presses Ctrl+C."""
        try:
            if resume:
                self.load_state()
            self.initialize()
            if not self.vision.verify_expected(self.expected_position(), self.inventory):
                raise RuntimeError(
                    "the table does not match the expected position; "
                    f"missing={sorted(self.vision.last_missing)}, "
                    f"extra={sorted(self.vision.last_extra)}"
                )
            # Only now replace an older saved game with this one.
            self.table_confirmed = True
            self.save_state()
            played = 0
            if self.resetting:
                print("Finishing the interrupted board reset.")
                self._prepare_next_game()
                resume = False
            while games is None or played < games:
                self.play_game(vary_opening=True, resume=resume)
                resume = False
                played += 1
                self.games_finished = played
                print(f"Game {self.game_number + 1}: {self.game_end}")
                self._prepare_next_game()
                if games is None or played < games:
                    time.sleep(pause_s)
        except KeyboardInterrupt:
            self.interrupted = True
        finally:
            self.hardware.stop_all()
            self.close()

    def _fault(self, detail: str) -> None:
        self.faulted = True
        self.last_fault = detail
        self.hardware.stop_all()

    def close(self) -> None:
        try:
            for player in self.players:
                player.close()
        finally:
            self.hardware.close()
            self.vision.release()
