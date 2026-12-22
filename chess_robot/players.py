"""Who chooses the moves: Stockfish (found on this computer) or random legal moves."""

from __future__ import annotations

import os
import random
import shutil
import sys
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import chess
import chess.engine

from .logging_config import get_logger

log = get_logger("players")

# Both sides use identical strength for a fair match.
DEFAULT_ENGINE_ELO = 1700
DEFAULT_ENGINE_SKILL = 10
DEFAULT_MOVE_TIME_S = 1.0
DEFAULT_WHITE_ELO = DEFAULT_ENGINE_ELO
DEFAULT_BLACK_ELO = DEFAULT_ENGINE_ELO
DEFAULT_WHITE_SKILL = DEFAULT_ENGINE_SKILL
DEFAULT_BLACK_SKILL = DEFAULT_ENGINE_SKILL

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class EngineUnavailable(RuntimeError):
    """Stockfish is missing, or keeps failing."""


def find_engine(engine: str | Path | None = None) -> str:
    """Locate Stockfish: an explicit choice, then this project's copy, then the system's."""
    choice = engine or os.environ.get("CHESS_ROBOT_ENGINE")
    if choice:
        found = shutil.which(str(choice))
        if found is None:
            raise EngineUnavailable(f"no chess engine at {choice}")
        return found
    name = "stockfish.exe" if sys.platform == "win32" else "stockfish"
    for folder in (Path.cwd(), PROJECT_ROOT):
        if found := shutil.which(str(folder / name)):
            return found
    # Debian and Ubuntu install games outside the PATH of some accounts.
    if found := shutil.which("stockfish") or shutil.which("/usr/games/stockfish"):
        return found
    raise EngineUnavailable(
        "Stockfish is not installed. Run `python setup_stockfish.py`, "
        "or name the program with --engine"
    )


class Player(Protocol):
    def choose_move(
        self, board: chess.Board, excluded: Collection[chess.Move] = ()
    ) -> chess.Move:
        ...

    def close(self) -> None:
        ...


@dataclass(frozen=True)
class EngineProfile:
    name: str
    elo: int
    skill: int
    move_time_s: float


DEFAULT_PROFILES = (
    EngineProfile("Stockfish White", DEFAULT_ENGINE_ELO, DEFAULT_ENGINE_SKILL, DEFAULT_MOVE_TIME_S),
    EngineProfile("Stockfish Black", DEFAULT_ENGINE_ELO, DEFAULT_ENGINE_SKILL, DEFAULT_MOVE_TIME_S),
)


class RandomPlayer:
    name = "Random"

    def __init__(self, seed: int | None = None) -> None:
        self.random = random.Random(seed)

    def choose_move(
        self, board: chess.Board, excluded: Collection[chess.Move] = ()
    ) -> chess.Move:
        return self.random.choice([move for move in board.legal_moves if move not in excluded])

    def close(self) -> None:
        pass


class StockfishPlayer:
    def __init__(self, executable: str | Path | None, profile: EngineProfile) -> None:
        self.profile = profile
        self.executable = find_engine(executable)
        self.engine = self._start()

    @property
    def name(self) -> str:
        return f"Stockfish ({self.profile.elo})"

    def _start(self) -> chess.engine.SimpleEngine:
        try:
            engine = chess.engine.SimpleEngine.popen_uci(self.executable)
        except (OSError, chess.engine.EngineError, TimeoutError) as exc:
            raise EngineUnavailable(f"{self.executable} did not start: {exc}") from exc
        options: dict[str, int | bool] = {}
        if "UCI_LimitStrength" in engine.options:
            options["UCI_LimitStrength"] = True
        if "UCI_Elo" in engine.options:
            option = engine.options["UCI_Elo"]
            minimum = int(option.min or self.profile.elo)
            maximum = int(option.max or self.profile.elo)
            options["UCI_Elo"] = max(minimum, min(maximum, self.profile.elo))
        if "Skill Level" in engine.options:
            options["Skill Level"] = self.profile.skill
        if options:
            engine.configure(options)
        return engine

    def choose_move(
        self, board: chess.Board, excluded: Collection[chess.Move] = ()
    ) -> chess.Move:
        allowed = [move for move in board.legal_moves if move not in excluded] if excluded else None
        limit = chess.engine.Limit(time=self.profile.move_time_s)
        try:
            result = self.engine.play(board, limit, root_moves=allowed)
        except (chess.engine.EngineError, TimeoutError) as exc:
            # The board is untouched while the engine thinks, so a crashed engine can
            # simply be started again. A second failure in a row is a real problem.
            log.warning("%s failed (%s); restarting it", self.profile.name, exc)
            self.close()
            self.engine = self._start()
            try:
                result = self.engine.play(board, limit, root_moves=allowed)
            except (chess.engine.EngineError, TimeoutError) as again:
                raise EngineUnavailable(f"{self.profile.name} keeps failing: {again}") from again
        if result.move is None:
            raise EngineUnavailable(f"{self.profile.name} returned no move")
        return result.move

    def close(self) -> None:
        try:
            self.engine.quit()
        except (chess.engine.EngineError, TimeoutError):
            self.engine.close()
