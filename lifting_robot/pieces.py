"""Where the 34 pieces are, and which carries a chess move or a board reset takes.

Places are squares (``e4``) and tray places (``ivory:0`` to ``ivory:15``, and ``red``).
An arm keeps what it captures in its own trays: at most 15 pieces, beside its spare queen.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, replace

import chess

from .geometry import SLOTS, Side, reaches, slot_name


@dataclass(frozen=True)
class Piece:
    side: Side
    kind: str  # the printed shape: P N B R Q K
    home: str
    stands_for: str | None = None  # a pawn that was promoted when no spare was free

    @property
    def plays_as(self) -> str:
        return self.stands_for or self.kind

    @property
    def title(self) -> str:
        return f"{self.side.value} {chess.piece_name(chess.PIECE_SYMBOLS.index(self.kind.lower()))}"


@dataclass(frozen=True)
class Carry:
    side: Side  # the arm that does it
    piece: str
    source: str
    destination: str


def side_of(color: chess.Color) -> Side:
    return Side.IVORY if color is chess.WHITE else Side.RED


class PieceSet:
    def __init__(self) -> None:
        self.pieces: dict[str, Piece] = {}
        for square, piece in chess.Board().piece_map().items():
            home = chess.square_name(square)
            side = side_of(piece.color)
            self.pieces[f"{side.value}-{piece.symbol().upper()}-{home}"] = Piece(side, piece.symbol().upper(), home)
        for side in Side:
            self.pieces[f"{side.value}-Q-spare"] = Piece(side, "Q", slot_name(side, 0))
        self.places = {name: piece.home for name, piece in self.pieces.items()}

    def copy(self) -> "PieceSet":
        other = PieceSet()
        other.pieces, other.places = dict(self.pieces), dict(self.places)
        return other

    def at(self, place: str) -> str | None:
        return next((name for name, spot in self.places.items() if spot == place), None)

    def move(self, name: str, destination: str) -> None:
        if (there := self.at(destination)) is not None and there != name:
            raise ValueError(f"{destination} is taken by {there}")
        self.places[name] = destination

    def free_slot(self, side: Side) -> str:
        taken = set(self.places.values())
        for index in range(SLOTS):
            if (slot := slot_name(side, index)) not in taken:
                return slot
        raise ValueError(f"the {side.value} trays are full")

    def board(self) -> chess.Board:
        """The chess position that the pieces on the board show."""
        board = chess.Board(None)
        for name, place in self.places.items():
            if ":" not in place:
                piece = self.pieces[name]
                board.set_piece_at(
                    chess.parse_square(place),
                    chess.Piece(chess.PIECE_SYMBOLS.index(piece.plays_as.lower()), piece.side is Side.IVORY),
                )
        return board

    def check(self, board: chess.Board) -> None:
        if self.board().piece_map() != board.piece_map():
            raise ValueError("the pieces do not match the chess position")

    def describe(self) -> str:
        """For a person who has to put the table right."""
        rows = str(self.board()).split("\n")
        lines = [f"{8 - i}  {row}" for i, row in enumerate(rows)]
        lines += [
            "   a b c d e f g h",
            "Capital letters are ivory.",
            "",
            "Tray places as their owner sees them, each row counted from the owner's end:",
            "1-4 far left, 5-8 left beside the board, 9-12 right beside the board, 13-16 far right.",
        ]
        for side in Side:
            stored = [
                f"{int(place.split(':')[1]) + 1} {self.pieces[name].title}"
                for name, place in sorted(self.places.items(), key=lambda item: (len(item[1]), item[1]))
                if place.startswith(side.value + ":")
            ]
            lines.append(f"{side.value} trays: {', '.join(stored) or 'empty'}")
        for name, piece in self.pieces.items():
            if piece.stands_for:
                role = chess.piece_name(chess.PIECE_SYMBOLS.index(piece.stands_for.lower()))
                lines.append(f"The {piece.title} on {self.places[name]} plays as a {role}.")
        return "\n".join(lines)


def plan_move(board: chess.Board, pieces: PieceSet, move: chess.Move) -> tuple[list[Carry], PieceSet]:
    """The carries for a legal move, and the pieces after it."""
    if move not in board.legal_moves:
        raise ValueError(f"illegal move: {move.uci()}")
    pieces.check(board)
    state, carries = pieces.copy(), []
    side = side_of(board.turn)
    source, target = chess.square_name(move.from_square), chess.square_name(move.to_square)

    def carry(place: str, destination: str, by: Side = side) -> None:
        name = state.at(place)
        if name is None:
            raise ValueError(f"no piece on {place}")
        state.move(name, destination)
        carries.append(Carry(by, name, place, destination))

    if board.is_capture(move):
        victim = target
        if board.is_en_passant(move):
            victim = chess.square_name(chess.square(chess.square_file(move.to_square), chess.square_rank(move.from_square)))
        carry(victim, state.free_slot(side))
    if move.promotion:
        kind = chess.piece_symbol(move.promotion).upper()
        spares = [
            place
            for name, place in state.places.items()
            if ":" in place and (state.pieces[name].side, state.pieces[name].kind) == (side, kind)
        ]
        # Own trays first. A captured piece in the other trays is fetched by the arm there.
        spares.sort(key=lambda place: (not reaches(side, place), int(place.split(":")[1])))
        if spares:
            owner = Side(spares[0].split(":")[0])
            carry(spares[0], target, owner)
            carry(source, spares[0], owner)
        else:
            pawn = state.at(source)
            assert pawn is not None
            carry(source, target)
            state.pieces[pawn] = replace(state.pieces[pawn], stands_for=kind)
    else:
        carry(source, target)
    if board.is_castling(move):
        rank = target[1]
        carry(*(("h" + rank, "f" + rank) if target[0] == "g" else ("a" + rank, "d" + rank)))
    after = board.copy()
    after.push(move)
    state.check(after)
    return carries, state


def plan_reset(pieces: PieceSet) -> Iterator[Carry]:
    """Carries that bring every piece home. Pieces of one kind may swap homes.

    The caller does each carry and then moves the piece in ``pieces``.
    """
    kinds = {piece.home: (piece.side, piece.kind) for piece in pieces.pieces.values()}
    for _ in range(300):
        astray = [
            name
            for name, place in pieces.places.items()
            if kinds.get(place) != (pieces.pieces[name].side, pieces.pieces[name].kind)
        ]
        if not astray:
            return
        yield _next_home(pieces, kinds, astray)
    raise RuntimeError("the reset does not end")


def _next_home(pieces: PieceSet, kinds: dict[str, tuple[Side, str]], astray: list[str]) -> Carry:
    taken = set(pieces.places.values())
    # An empty square that is nobody's home
    middle = next(sq for r in "3456" for f in "abcdefgh" if (sq := f + r) not in taken)
    relay = None
    for name in astray:
        piece, place = pieces.pieces[name], pieces.places[name]
        for home, kind in kinds.items():
            if kind != (piece.side, piece.kind) or home in taken:
                continue
            for side in (piece.side, piece.side.other):
                if reaches(side, place) and reaches(side, home):
                    return Carry(side, name, place, home)
            relay = Carry(Side(place.split(":")[0]), name, place, middle)
    if relay:  # from one side's trays to the other's: the arms hand it over on the board
        return relay
    # Every free home belongs to a piece whose way is blocked: clear one of the homes.
    for name in astray:
        place = pieces.places[name]
        if place in kinds:
            side = Side(place.split(":")[0]) if ":" in place else pieces.pieces[name].side
            return Carry(side, name, place, middle)
    raise RuntimeError("no piece can be moved home")

