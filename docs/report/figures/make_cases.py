"""Makes the board pictures of Section 9 (case studies).

Same style as the slides and the demo video: squares #f3e3d3 / #b5835a, a green arrow for the
move of the stronger level and a red arrow for the move of the weaker level.
Run from the repository root:  python docs/report/figures/make_cases.py
Needs python-chess and Microsoft Edge (headless) to turn the SVG into a PNG.
"""
import os
import subprocess
import tempfile

import chess
import chess.svg

HERE = os.path.dirname(os.path.abspath(__file__))
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
COLORS = {"square light": "#f3e3d3", "square dark": "#b5835a", "margin": "#212121", "coord": "#e5e5e5"}
GREEN, RED = "#2E7D32E6", "#C00000E6"
SIZE = 900

# name: (FEN, move of the stronger level, move of the weaker level), as in the demo video
BOARDS = {
    "case_trap": ("6k1/8/4p3/3p4/8/8/8/3Q2K1 w - - 0 1", "Qd4", "Qxd5"),          # Level 4 / Level 1
    "case_wac006": ("7k/p7/1R5K/6r1/6p1/6P1/8/8 w - - 0 1", "Rb7", "Rb8+"),        # Level 3 / Level 2
    "case_wac013": ("5rk1/pp4p1/2n1p2p/2Npq3/2p5/6P1/P3P1BP/R4Q1K w - - 0 1", "Qxf8+", "Qg1"),
    "case_game489": ("r2qr2k/1bp2p1B/1p3p1Q/3p4/1b1P4/5N2/PP2NPPP/n4K1R w - - 6 21", "Bg6+", "Be4+"),
}


def render(name, fen, good, bad):
    board = chess.Board(fen)
    good, bad = board.parse_san(good), board.parse_san(bad)          # raises if not legal
    arrows = [chess.svg.Arrow(bad.from_square, bad.to_square, color=RED),
              chess.svg.Arrow(good.from_square, good.to_square, color=GREEN)]
    svg = chess.svg.board(board, size=SIZE, coordinates=True, colors=COLORS, arrows=arrows)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
        f.write(f'<!DOCTYPE html><html><body style="margin:0;background:#212121">{svg}</body></html>')
    png = os.path.join(HERE, f"{name}.png")
    subprocess.run([EDGE, "--headless", "--disable-gpu", "--hide-scrollbars", f"--screenshot={png}",
                    f"--window-size={SIZE},{SIZE}", "file:///" + f.name.replace("\\", "/")],
                   check=True, capture_output=True)
    os.remove(f.name)
    print("wrote", png)


for name, (fen, good, bad) in BOARDS.items():
    render(name, fen, good, bad)
