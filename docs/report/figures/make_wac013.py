"""Makes figures/wac013.pdf (Section 8, Experiment 5): puzzle WAC.013 with the two key moves.

Run from the repository root: python docs/report/figures/make_wac013.py
Needs python-chess and rsvg-convert (librsvg).
"""
import subprocess
import tempfile

import chess
import chess.svg

FEN = "5rk1/pp4p1/2n1p2p/2Npq3/2p5/6P1/P3P1BP/R4Q1K w - - 0 1"   # WAC.013, bm Qxf8+
ARROWS = [(chess.F1, chess.F8), (chess.C5, chess.D7)]          # Qxf8+, then Nd7+

svg = chess.svg.board(chess.Board(FEN), arrows=ARROWS, size=360, coordinates=True)
with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as f:
    f.write(svg)
subprocess.run(["rsvg-convert", "-f", "pdf", "-o", "docs/report/figures/wac013.pdf", f.name],
               check=True)
