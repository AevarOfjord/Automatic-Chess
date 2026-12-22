"""One check of everything a game needs, before any arm moves."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import chess

from .config import ArmId, RobotConfig
from .geometry import unreachable, validate_layout
from .hardware import DualArmHardware
from .inventory import PhysicalInventory
from .players import DEFAULT_PROFILES, StockfishPlayer
from .vision import BoardVision


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str


def occupancy_picture(vision: BoardVision, expected: set[str]) -> str:
    """The board as the camera sees it: ``#`` seen, ``.`` empty, ``!`` missing, ``+`` extra."""
    seen = vision.detect_occupancy()
    rows = []
    for rank in range(7, -1, -1):
        cells = []
        for file in range(8):
            name = chess.square_name(chess.square(file, rank))
            cells.append({(1, 1): "#", (0, 0): ".", (0, 1): "!", (1, 0): "+"}[
                (int(name in seen), int(name in expected))
            ])
        rows.append(f"{rank + 1}  {' '.join(cells)}")
    return "\n".join([*rows, "   a b c d e f g h"])


def signal_margin(vision: BoardVision, expected: set[str]) -> tuple[float, float]:
    """Weakest signal on a square with a piece, and strongest on one without."""
    signals = vision.cell_signals(chess.SQUARE_NAMES)
    return (
        min((signals[name] for name in expected), default=float("inf")),
        max((value for name, value in signals.items() if name not in expected), default=0.0),
    )


def _attempt(name: str, action: Callable[[], str]) -> Check:
    try:
        return Check(name, True, action())
    except Exception as exc:  # noqa: BLE001 - each check reports its own failure
        return Check(name, False, str(exc) or type(exc).__name__)


def run_checks(
    config: RobotConfig,
    *,
    engine: str | None,
    random_moves: bool,
    open_vision: Callable[[], BoardVision],
    open_hardware: Callable[[], DualArmHardware],
    state_path: Path,
) -> list[Check]:
    def geometry() -> str:
        failures = list(unreachable(validate_layout(config)))
        if failures:
            arm, name, result = failures[0]
            raise RuntimeError(f"{arm.value} cannot reach {name}: {result.reason}")
        return "every square and rack slot is in reach"

    def moves() -> str:
        if random_moves:
            return "random moves, no engine needed"
        player = StockfishPlayer(engine, DEFAULT_PROFILES[0])
        try:
            player.choose_move(chess.Board())
        finally:
            player.close()
        return player.executable

    def camera() -> str:
        vision = open_vision()
        try:
            board = chess.Board()
            if vision.verify_expected(board, PhysicalInventory()):
                return "sees the starting position"
            raise RuntimeError(
                f"does not see the starting position; missing={sorted(vision.last_missing)}, "
                f"extra={sorted(vision.last_extra)}. Look closer with camera-check"
            )
        finally:
            vision.release()

    checks = [_attempt("Geometry", geometry), _attempt("Moves", moves), _attempt("Camera", camera)]
    try:
        hardware = open_hardware()
    except Exception as exc:  # noqa: BLE001 - a missing port is a finding, not a crash
        checks.append(Check("Gateway", False, str(exc)))
    else:
        try:
            for arm in ArmId:

                def arm_status(arm: ArmId = arm) -> str:
                    telemetry = hardware.status(arm).telemetry
                    if config.pickup_sensor and telemetry.get("pickup") is True:
                        raise RuntimeError(
                            "answers, but its pickup sensor reports a piece at rest"
                        )
                    return "answers, emergency stop released"

                checks.append(_attempt(f"{arm.value.title()} arm", arm_status))
        finally:
            hardware.close()
    if state_path.exists():
        checks.append(Check("Saved game", True, "present; `run --resume` continues it"))
    return checks
