"""Full-size artwork: the play surface and the 32 puck labels.

    python cad/print_sheets.py      # writes cad/print/*.pdf

Print at 100 %. ``board_700x460.pdf`` is one page in the real size, for a print shop
(matt adhesive vinyl or matt paper). ``puck_labels_A4.pdf`` fits a home printer.
"""

from __future__ import annotations

from pathlib import Path

import chess
import dimensions as d
import matplotlib

matplotlib.use("pdf")
import matplotlib.pyplot as plt  # noqa: E402
from chess_robot.config import ArmId  # noqa: E402
from chess_robot.geometry import BoardLayout  # noqa: E402
from matplotlib.patches import Circle, Rectangle  # noqa: E402

OUT = Path(__file__).resolve().parent / "print"
MM = 1 / 25.4
PT_PER_MM = 72 * MM
FONT = "DejaVu Sans"  # comes with matplotlib and has the chess figures

# Middle tones: the white rim of every puck stands out on all of them for the camera.
LIGHT, DARK, BORDER = "#c8b083", "#66775c", "#4a4d50"
WHITE_RACK, BLACK_RACK, INK = "#b5b2aa", "#85888b", "#23262a"
FIGURES = {"K": "\u265a", "Q": "\u265b", "R": "\u265c", "B": "\u265d", "N": "\u265e", "P": "\u265f"}
LABEL_D = d.PUCK_D - 1.0
CORE_D = 20.0  # the rim outside it stays white: the infrared sensor looks there


def sheet(width: float, height: float):
    plt.rcParams["pdf.fonttype"] = 42
    figure = plt.figure(figsize=(width * MM, height * MM))
    axes = figure.add_axes((0, 0, 1, 1))
    axes.set_axis_off()
    return figure, axes


def draw_board(axes) -> None:
    config, layout = d.CONFIG, BoardLayout(d.CONFIG)
    size = config.square_size_mm
    axes.set_xlim(-d.SURFACE_W / 2, d.SURFACE_W / 2)
    axes.set_ylim(-d.SURFACE_H / 2, d.SURFACE_H / 2)
    axes.add_patch(Rectangle((-d.SURFACE_W / 2, -d.SURFACE_H / 2), d.SURFACE_W, d.SURFACE_H, color=BORDER, lw=0))

    def cell(point, colour, edge=None) -> None:
        axes.add_patch(Rectangle((point.x_mm - size / 2, point.y_mm - size / 2), size, size,
                                 facecolor=colour, edgecolor=edge or colour, lw=0.5 if edge else 0))
        for dx, dy in ((2, 0), (0, 2)):  # cross on the centre: drilling and calibration
            axes.plot([point.x_mm - dx, point.x_mm + dx], [point.y_mm - dy, point.y_mm + dy],
                      color=INK, lw=0.4, solid_capstyle="butt")

    for square in chess.SQUARES:
        light = (chess.square_file(square) + chess.square_rank(square)) % 2
        cell(layout.square(chess.square_name(square)), LIGHT if light else DARK)
    for arm, colour in ((ArmId.WHITE, WHITE_RACK), (ArmId.BLACK, BLACK_RACK)):
        for index in range(16):
            point = layout.dead_slot(arm, index)
            cell(point, colour, INK)
            axes.text(point.x_mm - 22, point.y_mm + 22, f"{arm.value[0]}{index + 1}", fontsize=6,
                      color=INK, ha="left", va="top", family=FONT)

    text = {"color": "#e8e6e0", "ha": "center", "va": "center", "family": FONT, "weight": "bold"}
    half = config.board_size_mm / 2
    for index in range(8):
        along = -half + (index + 0.5) * size
        for side in (-1, 1):
            turn = 0 if side < 0 else 180
            axes.text(along, side * (half + 9), "abcdefgh"[index], fontsize=22, rotation=turn, **text)
            axes.text(side * (half + 10), along, str(index + 1), fontsize=22, rotation=turn, **text)


def board() -> None:
    figure, axes = sheet(d.SURFACE_W, d.SURFACE_H)
    draw_board(axes)
    figure.savefig(OUT / "board_700x460.pdf")
    plt.close(figure)


def draw_label(axes, x: float, y: float, piece: str, white: bool) -> None:
    axes.add_patch(Circle((x, y), LABEL_D / 2, facecolor="white", edgecolor="#999999", lw=0.3))
    axes.add_patch(Circle((x, y), CORE_D / 2, facecolor="white" if white else "#111111",
                          edgecolor="#111111", lw=1.2))
    axes.text(x, y - 0.4, FIGURES[piece], fontsize=13 * PT_PER_MM, family=FONT, ha="center",
              va="center_baseline", color="#111111" if white else "white")


def labels() -> None:
    figure, axes = sheet(210, 297)
    axes.set_xlim(0, 210)
    axes.set_ylim(0, 297)
    pieces = "RNBQKBNR" + "P" * 8
    for row, (white, piece) in enumerate((w, p) for w in (True, False) for p in pieces):
        draw_label(axes, 30 + 37 * (row % 5), 265 - 34 * (row // 5), piece, white)
    axes.plot([55, 155], [15, 15], color="black", lw=0.6)
    for x in (55, 155):
        axes.plot([x, x], [12, 18], color="black", lw=0.6)
    axes.text(105, 19, "This line must measure 100 mm", ha="center", fontsize=9, family=FONT)
    figure.savefig(OUT / "puck_labels_A4.pdf")
    plt.close(figure)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    board()
    labels()
