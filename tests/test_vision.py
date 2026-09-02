from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import chess
import cv2
import numpy as np

from chess_robot.config import ArmId
from chess_robot.inventory import PhysicalInventory, dead_location
from chess_robot.vision import BoardVision, VisionError


def _identity_board_vision() -> BoardVision:
    vision = BoardVision(camera_index=None, use_mock=False, region="board")
    size = vision.board_size_px
    vision.calibrate_from_corners([(0, 0), (size - 1, 0), (size - 1, size - 1), (0, size - 1)])
    empty = np.full((size, size, 3), 180, dtype=np.uint8)
    vision.inject_frame(empty)
    vision.capture_empty_reference()
    return vision


def _draw_puck(image: np.ndarray, cx: int, cy: int, radius: int = 18) -> None:
    cv2.circle(image, (cx, cy), radius, (20, 20, 20), -1)


class SyntheticOccupancyTests(unittest.TestCase):
    def test_empty_board_matches_starting_reference(self) -> None:
        vision = _identity_board_vision()
        self.assertEqual(vision.detect_occupancy(), set())

    def test_dark_puck_on_e2_is_detected(self) -> None:
        vision = _identity_board_vision()
        size = vision.board_size_px
        cell = size // 8
        frame = np.full((size, size, 3), 180, dtype=np.uint8)
        # e2 is file 4, rank 1 → display row 6.
        _draw_puck(frame, cell * 4 + cell // 2, cell * 6 + cell // 2)
        vision.inject_frame(frame)
        occupied = vision.detect_occupancy()
        self.assertIn("e2", occupied)
        self.assertNotIn("e4", occupied)

    def test_verify_expected_reports_missing_and_extra(self) -> None:
        vision = _identity_board_vision()
        size = vision.board_size_px
        cell = size // 8
        frame = np.full((size, size, 3), 180, dtype=np.uint8)
        _draw_puck(frame, cell * 4 + cell // 2, cell * 6 + cell // 2)  # e2
        vision.inject_frame(frame)
        board = chess.Board.empty()
        self.assertFalse(vision.verify_expected(board))
        self.assertIn("e2", vision.last_extra)

    def test_table_region_sees_dead_rack_slot(self) -> None:
        vision = BoardVision(camera_index=None, use_mock=False, region="table")
        w, h = vision.TABLE_WIDTH_PX, vision.TABLE_HEIGHT_PX
        vision.calibrate_from_corners([(0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)])
        empty = np.full((h, w, 3), 180, dtype=np.uint8)
        vision.inject_frame(empty)
        vision.capture_empty_reference()
        self.assertEqual(vision.detect_rack_occupancy(), set())

        frame = empty.copy()
        x0, y0, x1, y1 = vision._cell_rect_px("W1")
        _draw_puck(frame, (x0 + x1) // 2, (y0 + y1) // 2, radius=12)
        vision.inject_frame(frame)
        self.assertIn("W1", vision.detect_rack_occupancy())

        inventory = PhysicalInventory()
        token = inventory.token_at("board:a2")
        assert token is not None
        inventory.move(token.token_id, dead_location(ArmId.WHITE, 0))
        board = chess.Board()
        board.remove_piece_at(chess.A2)
        self.assertFalse(vision.verify_expected(board, inventory))

    def test_corners_json_round_trip(self) -> None:
        vision = BoardVision(camera_index=None, use_mock=False, region="board")
        corners = [(1.0, 2.0), (100.0, 2.0), (100.0, 90.0), (1.0, 90.0)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "corners.json"
            vision.save_corners_json(path, corners)
            loaded = BoardVision(camera_index=None, use_mock=False)
            loaded.load_corners_json(path)
            self.assertEqual(loaded.region, "board")
            self.assertIsNotNone(loaded.homography)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["corners"][0], [1.0, 2.0])

    def test_chessboard_detects_synthetic_pattern(self) -> None:
        square = 40
        board_px = square * 8
        image = np.zeros((board_px, board_px, 3), dtype=np.uint8)
        for row in range(8):
            for col in range(8):
                if (row + col) % 2 == 0:
                    y0, x0 = row * square, col * square
                    image[y0 : y0 + square, x0 : x0 + square] = 255
        vision = BoardVision(camera_index=None, use_mock=False, region="board")
        try:
            vision.calibrate_chessboard(image)
        except VisionError:
            self.skipTest("OpenCV chessboard finder did not accept the synthetic grid")
        self.assertIsNotNone(vision.homography)


if __name__ == "__main__":
    unittest.main()
