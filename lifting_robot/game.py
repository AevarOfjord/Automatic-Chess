"""Plays chess with both arms, and remembers the table so that a stopped game can go on."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import asdict, replace
from pathlib import Path

import chess
import chess.pgn

from chess_robot.players import Player

from .calibration import write_json
from .geometry import Side
from .pieces import Carry, PieceSet, plan_move, plan_reset
from .robot import Robot


class Game:
    def __init__(
        self,
        robot: Robot,
        players: tuple[Player, Player],
        state_path: Path,
        pgn_path: Path | None = None,
        say: Callable[[str], None] = print,
    ) -> None:
        self.robot = robot
        self.players = players
        self.state_path = state_path
        self.pgn_path = pgn_path
        self.say = say
        self.number = 0
        self.board = chess.Board()
        self.pieces = PieceSet()
        # A move that is under way: its carries that are not finished yet
        self.move: chess.Move | None = None
        self.todo: list[Carry] = []
        self.carrying: Carry | None = None
        self.resetting = False
        self.recorded = False
        # Called with "start" before every move, and with "reset" before every piece that goes home
        self.between: Callable[[str], None] = lambda doing: None

    # --- memory

    def save(self) -> None:
        write_json(
            self.state_path,
            {
                "number": self.number,
                "moves": [move.uci() for move in self.board.move_stack],
                "places": self.pieces.places,
                "stands_for": {n: p.stands_for for n, p in self.pieces.pieces.items() if p.stands_for},
                "move": self.move.uci() if self.move else None,
                "todo": [asdict(carry) for carry in self.todo],
                "carrying": asdict(self.carrying) if self.carrying else None,
                "resetting": self.resetting,
                "recorded": self.recorded,
            },
        )

    def load(self) -> None:
        if not self.state_path.exists():
            raise ValueError("no stopped game is saved; start without --resume")
        data = json.loads(self.state_path.read_text(encoding="utf-8"))
        board = chess.Board()
        for uci in data["moves"]:
            board.push_uci(uci)
        pieces = PieceSet()
        if set(data["places"]) != set(pieces.places):
            raise ValueError(f"{self.state_path} does not list the pieces of this set")
        pieces.places = data["places"]
        for name, kind in data["stands_for"].items():
            pieces.pieces[name] = replace(pieces.pieces[name], stands_for=kind)

        def carry(values: dict) -> Carry:
            return Carry(**{**values, "side": Side(values["side"])})

        self.number, self.board, self.pieces = data["number"], board, pieces
        self.move = chess.Move.from_uci(data["move"]) if data["move"] else None
        self.todo = [carry(values) for values in data["todo"]]
        self.carrying = carry(data["carrying"]) if data["carrying"] else None
        self.resetting, self.recorded = data["resetting"], data["recorded"]
        if not self.resetting and self.move is None:
            pieces.check(board)

    def describe(self) -> str:
        """What the table has to look like before the game goes on."""
        text = self.pieces.describe()
        if self.carrying:
            piece = self.pieces.pieces[self.carrying.piece]
            text += (
                f"\n\nThe {piece.title} was on its way from {spoken(self.carrying.source)} to "
                f"{spoken(self.carrying.destination)}. Put it back on {spoken(self.carrying.source)}."
            )
        return text

    # --- playing

    def _carry(self, carry: Carry) -> None:
        self.carrying = carry
        self.save()
        self.robot.carry(carry.side, carry.source, carry.destination)
        self.pieces.move(carry.piece, carry.destination)
        self.carrying = None

    def _finish_move(self) -> None:
        """Does the carries that are left of the present move."""
        assert self.move is not None
        while self.todo:
            self._carry(self.todo[0])
            del self.todo[0]
            self.save()
        if self.move.promotion:
            name = self.pieces.at(chess.square_name(self.move.to_square))
            assert name is not None
            kind = chess.piece_symbol(self.move.promotion).upper()
            if self.pieces.pieces[name].kind != kind:
                self.pieces.pieces[name] = replace(self.pieces.pieces[name], stands_for=kind)
                self.say(f"No spare is free: the pawn on {self.pieces.places[name]} now plays as {kind}.")
        self.board.push(self.move)
        self.move = None
        self.pieces.check(self.board)
        self.save()
        self.robot.rest()

    def play_move(self, move: chess.Move) -> None:
        self.todo, _ = plan_move(self.board, self.pieces, move)
        self.move = move
        self.save()
        self._finish_move()

    def play(self, max_moves: int | None = None) -> str:
        """Plays on from the present position to the end, and returns the result."""
        if self.move:
            self.between("start")
        if self.move:  # a pause may have ended in a reset
            self._finish_move()
        while (outcome := self.board.outcome(claim_draw=True)) is None:
            if max_moves is not None and self.board.ply() >= max_moves:
                break
            self.between("start")
            white = self.number % 2  # the players swap sides every game
            player = self.players[white if self.board.turn is chess.WHITE else 1 - white]
            move = player.choose_move(self.board)
            self.say(f"{self.board.fullmove_number}{'.' if self.board.turn else '...'} {self.board.san(move)}")
            self.play_move(move)
        result = outcome.result() if outcome else "*"
        reason = outcome.termination.name.replace("_", " ").lower() if outcome else "stopped at the move limit"
        self.say(f"Game {self.number + 1}: {result} ({reason})")
        self._record(result, reason)
        return result

    def reset(self) -> None:
        """Brings every piece home. After a stop, calling it again goes on from where it was."""
        self.resetting = True
        self.save()
        for carry in plan_reset(self.pieces):
            self.between("reset")
            self._carry(carry)
            self.save()
        self.robot.rest()
        for name, piece in self.pieces.pieces.items():
            self.pieces.pieces[name] = replace(piece, stands_for=None)
        self.board = chess.Board()
        self.pieces.check(self.board)
        self.number += 1
        self.resetting = self.recorded = False
        self.save()

    def abandon(self) -> bool:
        """Gives up the present game, for a reset. False if there is nothing to put back."""
        if not (self.board.move_stack or self.move or self.resetting or self.carrying) and not any(plan_reset(self.pieces)):
            return False
        if self.board.move_stack and not self.resetting:
            self._record("*", "ended with the reset button")
        self.move, self.todo, self.carrying = None, [], None
        self.resetting = True
        self.save()
        return True

    def run(self, games: int | None = None, max_moves: int | None = None) -> None:
        """Plays and resets until ``games`` are done, counted from the saved game number."""
        while games is None or self.number < games:
            if not self.resetting:
                self.play(max_moves)
            self.reset()

    def _record(self, result: str, reason: str) -> None:
        if self.pgn_path is None or self.recorded:
            return
        game = chess.pgn.Game.from_board(self.board)
        white = self.number % 2
        game.headers.update(
            {
                "Event": "Lifting chess robot",
                "Date": time.strftime("%Y.%m.%d"),
                "Round": str(self.number + 1),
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
        self.save()


def spoken(place: str) -> str:
    if ":" not in place:
        return place
    side, index = place.split(":")
    return f"place {int(index) + 1} of the {side} trays"
