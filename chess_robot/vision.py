from __future__ import annotations

import json
import time
from pathlib import Path

import chess
import cv2
import numpy as np

from .config import ArmId, RobotConfig
from .geometry import BoardLayout
from .inventory import DEAD_SLOTS_PER_ARM, PhysicalInventory, dead_label


class VisionError(RuntimeError):
    pass


class BoardVision:
    """Overhead occupancy detector for the playable board and optional dead racks.

    Piece identity remains PC-authoritative. Vision only answers "is this cell
    occupied?". Default region is the 8×8 board; ``region="table"`` also covers
    W1…W16 / B1…B16 using the same millimetre layout as the planner.
    """

    BOARD_SIZE_PX = 800
    TABLE_WIDTH_PX = 960
    TABLE_HEIGHT_PX = 600
    # Cameras queue frames. After a long arm move the queue still holds pictures
    # taken before the piece arrived, so drop them before looking.
    STALE_FRAMES = 5
    VERIFY_ATTEMPTS = 3
    VERIFY_RETRY_S = 0.4

    def __init__(
        self,
        camera_index: int | None = 0,
        use_mock: bool = True,
        board_size_px: int = BOARD_SIZE_PX,
        difference_threshold: float = 18.0,
        region: str = "board",
        config: RobotConfig | None = None,
    ) -> None:
        if region not in {"board", "table"}:
            raise ValueError("region must be 'board' or 'table'")
        self.use_mock = use_mock
        self.board_size_px = board_size_px
        self.difference_threshold = difference_threshold
        self.region = region
        self.config = config or RobotConfig()
        self.layout = BoardLayout(self.config)
        self.homography: np.ndarray | None = None
        self.empty_reference: np.ndarray | None = None
        self.mock_next_result: bool | None = None
        self.last_missing: set[str] = set()
        self.last_extra: set[str] = set()
        self._injected_frame: np.ndarray | None = None
        self.cap: cv2.VideoCapture | None = None
        if not use_mock and camera_index is not None:
            self.cap = cv2.VideoCapture(camera_index)
            if not self.cap.isOpened():
                raise VisionError(f"could not open camera index {camera_index}")

    @property
    def warped_size(self) -> tuple[int, int]:
        if self.region == "table":
            return (self.TABLE_WIDTH_PX, self.TABLE_HEIGHT_PX)
        return (self.board_size_px, self.board_size_px)

    def set_mock_result_once(self, valid: bool) -> None:
        self.mock_next_result = valid

    def inject_frame(self, frame: np.ndarray) -> None:
        """Supply a frame without a live camera (tests and file-based replay)."""
        self._injected_frame = frame

    def calibrate_from_corners(self, corners: list[tuple[float, float]]) -> None:
        if len(corners) != 4:
            raise ValueError("corners must be top-left, top-right, bottom-right, bottom-left")
        src = np.asarray(corners, dtype=np.float32)
        # Going round the wrong way would mirror the board, which no later check of
        # the symmetrical starting position could reveal.
        ahead, across = src[1] - src[0], src[3] - src[0]
        if ahead[0] * across[1] - ahead[1] * across[0] <= 0:
            raise VisionError(
                "corners are in the wrong order: go top-left, top-right, bottom-right, bottom-left"
            )
        width, height = self.warped_size
        dst = np.asarray(
            [(0, 0), (width - 1, 0), (width - 1, height - 1), (0, height - 1)],
            dtype=np.float32,
        )
        self.homography = cv2.getPerspectiveTransform(src, dst)

    def load_corners_json(self, path: str | Path) -> None:
        """Load pixel corners from JSON: ``{"region": "board"|"table", "corners": [[x,y], ...]}``."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        region = str(data.get("region", "board"))
        if region not in {"board", "table"}:
            raise VisionError(f"invalid calibration region: {region}")
        self.region = region
        corners = [(float(point[0]), float(point[1])) for point in data["corners"]]
        self.calibrate_from_corners(corners)

    def save_corners_json(self, path: str | Path, corners: list[tuple[float, float]]) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"region": self.region, "corners": [list(p) for p in corners]}, indent=2),
            encoding="utf-8",
        )

    def calibrate_chessboard(self, frame: np.ndarray | None = None) -> None:
        """Detect 7×7 inner corners of the 8×8 board and extrapolate outer corners."""
        if frame is None:
            frame = self._read_frame()
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
        ok, corners = cv2.findChessboardCorners(gray, (7, 7))
        if not ok or corners is None:
            raise VisionError("chessboard not found (need 7×7 inner corners of the 8×8 board)")
        pts = corners.reshape(-1, 2)
        inner_tl, inner_tr = pts[0], pts[6]
        inner_bl, inner_br = pts[42], pts[48]
        dx_top = (inner_tr - inner_tl) / 6.0
        dx_bot = (inner_br - inner_bl) / 6.0
        dy_left = (inner_bl - inner_tl) / 6.0
        dy_right = (inner_br - inner_tr) / 6.0
        outer = [
            inner_tl - dx_top - dy_left,
            inner_tr + dx_top - dy_right,
            inner_br + dx_bot + dy_right,
            inner_bl - dx_bot + dy_left,
        ]
        top, side = outer[1] - outer[0], outer[3] - outer[0]
        if top[0] * side[1] - top[1] * side[0] < 0:
            # The finder may list the grid column by column; put it back clockwise.
            outer[1], outer[3] = outer[3], outer[1]
        self.region = "board"
        self.calibrate_from_corners([(float(x), float(y)) for x, y in outer])

    def orient_to_a1(self) -> int:
        """Turn the calibration so that the only piece on the board stands on a1.

        Returns the correction in degrees. Every way of finding the board can end up
        turned round, and the starting position looks the same from both sides.
        """
        if self.homography is None or self.empty_reference is None:
            raise VisionError("find the board and capture the empty reference first")
        seen = self.detect_occupancy()
        # Quarter turns clockwise that bring each corner to a1's place (bottom left).
        turns = {frozenset({"a1"}): 0, frozenset({"h1"}): 1, frozenset({"h8"}): 2, frozenset({"a8"}): 3}
        quarter = turns.get(frozenset(seen))
        if quarter is None or (self.region == "table" and quarter % 2):
            raise VisionError(
                "expected exactly one piece, on a corner square of the board, but saw: "
                + (", ".join(sorted(seen)) or "nothing")
            )
        for _ in range(quarter):
            height = self.empty_reference.shape[0]
            turn = np.array([[0, -1, height - 1], [1, 0, 0], [0, 0, 1]], dtype=np.float64)
            self.homography = turn @ self.homography
            self.empty_reference = np.rot90(self.empty_reference, k=-1).copy()
        return quarter * 90

    def calibrate_interactive(self) -> list[tuple[float, float]]:
        if self.use_mock:
            return []
        frame = self._read_frame()
        corners: list[tuple[float, float]] = []
        window = "Chess Robot Calibration: TL, TR, BR, BL"

        def click(event: int, x: int, y: int, _flags: int, _param: object) -> None:
            if event == cv2.EVENT_LBUTTONDOWN and len(corners) < 4:
                corners.append((x, y))

        cv2.namedWindow(window)
        cv2.setMouseCallback(window, click)
        while len(corners) < 4:
            display = frame.copy()
            for x, y in corners:
                cv2.circle(display, (int(x), int(y)), 6, (0, 255, 0), -1)
            cv2.imshow(window, display)
            if cv2.waitKey(20) & 0xFF == 27:
                cv2.destroyWindow(window)
                raise VisionError("camera calibration cancelled")
        cv2.destroyWindow(window)
        self.calibrate_from_corners(corners)
        return corners

    def capture_empty_reference(self) -> None:
        if self.use_mock and self._injected_frame is None:
            return
        self.empty_reference = self.warped_board()

    def save_calibration(self, path: str | Path) -> None:
        if self.homography is None or self.empty_reference is None:
            raise VisionError("homography and empty-board reference are both required")
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            path,
            homography=self.homography,
            empty_reference=self.empty_reference,
            region=np.array(self.region),
        )

    def load_calibration(self, path: str | Path) -> None:
        if not Path(path).exists():
            raise VisionError(f"no camera calibration at {path}; run calibrate-camera first")
        data = np.load(Path(path), allow_pickle=False)
        self.homography = data["homography"]
        self.empty_reference = data["empty_reference"]
        if "region" in data:
            region = str(data["region"])
            if region in {"board", "table"}:
                self.region = region

    def _read_frame(self) -> np.ndarray:
        if self._injected_frame is not None:
            return self._injected_frame
        if self.cap is None:
            raise VisionError("camera is not active")
        for _ in range(self.STALE_FRAMES):
            self.cap.grab()
        ok, frame = self.cap.read()
        if not ok:
            raise VisionError("camera frame read failed")
        return frame

    def warped_board(self) -> np.ndarray:
        if self.homography is None:
            raise VisionError("board corners have not been calibrated")
        width, height = self.warped_size
        return cv2.warpPerspective(self._read_frame(), self.homography, (width, height))

    def _cell_rect_px(self, name: str) -> tuple[int, int, int, int]:
        """Return (x0, y0, x1, y1) in the warped image for a board square or rack slot."""
        width, height = self.warped_size
        if self.region == "board":
            square = chess.parse_square(name)
            file_index = chess.square_file(square)
            display_row = 7 - chess.square_rank(square)
            size = self.board_size_px // 8
            x0, y0 = file_index * size, display_row * size
            return x0, y0, x0 + size, y0 + size

        cfg = self.config
        if len(name) == 2 and name[0] in "abcdefgh" and name[1] in "12345678":
            point = self.layout.square(name)
        elif name[0] in {"W", "B"} and name[1:].isdigit():
            arm = ArmId.WHITE if name[0] == "W" else ArmId.BLACK
            index = int(name[1:]) - 1
            if not 0 <= index < DEAD_SLOTS_PER_ARM:
                raise VisionError(f"unknown rack cell: {name}")
            point = self.layout.dead_slot(arm, index)
        else:
            raise VisionError(f"unknown occupancy cell: {name}")

        half = cfg.square_size_mm / 2.0
        left = point.x_mm - half
        bottom = point.y_mm - half
        right = point.x_mm + half
        top = point.y_mm + half
        ox, oy = cfg.table_origin_x_mm, cfg.table_origin_y_mm
        tw, th = cfg.table_width_mm, cfg.table_height_mm

        def to_px(x_mm: float, y_mm: float) -> tuple[int, int]:
            u = int(round((x_mm - ox) / tw * (width - 1)))
            v = int(round((oy + th - y_mm) / th * (height - 1)))
            return u, v

        x0, y1 = to_px(left, bottom)
        x1, y0 = to_px(right, top)
        return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)

    def _cell_signal(self, current: np.ndarray, reference: np.ndarray, name: str) -> float:
        """How much a cell's middle differs from the empty board, lighting removed."""
        x0, y0, x1, y1 = self._cell_rect_px(name)
        inset = max(2, min(x1 - x0, y1 - y0) // 10)
        window = np.s_[y0 + inset : y1 - inset, x0 + inset : x1 - inset]
        if current[window].size == 0:
            return 0.0
        difference = np.atleast_3d(current[window].astype(np.float32) - reference[window])
        # A centred puck leaves the cell corners bare, so whatever changed there is
        # lighting. Remove it before judging the middle.
        size = max(2, min(difference.shape[:2]) // 6)
        corners = np.stack(
            [
                np.median(difference[rows, cols], axis=(0, 1))
                for rows in (np.s_[:size], np.s_[-size:])
                for cols in (np.s_[:size], np.s_[-size:])
            ]
        )
        difference -= np.median(corners, axis=0)
        # Judge the strongest colour channel: a red puck on an equally bright green
        # square is invisible in greyscale.
        return float(np.abs(difference).mean(axis=(0, 1)).max())

    def cell_signals(self, names: list[str]) -> dict[str, float]:
        """Signal per cell; ``difference_threshold`` and above counts as occupied."""
        if self.empty_reference is None:
            raise VisionError("capture an empty-board reference before detecting pieces")
        current = self.warped_board()
        return {name: self._cell_signal(current, self.empty_reference, name) for name in names}

    def _occupied_cells(self, names: list[str]) -> set[str]:
        signals = self.cell_signals(names)
        return {name for name, signal in signals.items() if signal >= self.difference_threshold}

    def detect_occupancy(self) -> set[str]:
        """Occupied chess squares (a1…h8)."""
        return self._occupied_cells([chess.square_name(square) for square in chess.SQUARES])

    def detect_rack_occupancy(self) -> set[str]:
        """Occupied dead-rack labels (W1…W16, B1…B16). Requires ``region="table"``."""
        if self.region != "table":
            return set()
        return self._occupied_cells(
            [dead_label(arm, index) for arm in ArmId for index in range(DEAD_SLOTS_PER_ARM)]
        )

    def verify_expected(
        self, board: chess.Board, inventory: PhysicalInventory | None = None
    ) -> bool:
        expected = {chess.square_name(square) for square in board.piece_map()}
        if self.use_mock and self._injected_frame is None:
            valid = True if self.mock_next_result is None else self.mock_next_result
            self.mock_next_result = None
            self.last_missing = set() if valid else set(expected)
            self.last_extra = set()
            return valid
        # A passing hand or shadow must not end an unattended game, so a live
        # camera gets a few looks. A real mismatch is still there on the last one.
        attempts = self.VERIFY_ATTEMPTS if self.cap is not None else 1
        for attempt in range(attempts):
            if attempt:
                time.sleep(self.VERIFY_RETRY_S)
            if self._matches(expected, inventory):
                return True
        return False

    def _matches(self, expected: set[str], inventory: PhysicalInventory | None) -> bool:
        actual = self.detect_occupancy()
        self.last_missing = expected - actual
        self.last_extra = actual - expected
        if inventory is not None and self.region == "table":
            expected_racks: set[str] = set()
            for arm in ArmId:
                for index, token_id in enumerate(inventory.dead_rack_contents(arm)):
                    if token_id is not None:
                        expected_racks.add(dead_label(arm, index))
            actual_racks = self.detect_rack_occupancy()
            self.last_missing |= expected_racks - actual_racks
            self.last_extra |= actual_racks - expected_racks
        return not self.last_missing and not self.last_extra

    def save_view(self, path: str | Path) -> None:
        """Save the straightened picture the occupancy check looks at."""
        if not cv2.imwrite(str(path), self.warped_board()):
            raise VisionError(f"could not write {path}")

    def release(self) -> None:
        if self.cap is not None:
            self.cap.release()
            self.cap = None
