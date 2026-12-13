"""Makes figures/horizon.pdf (Section 5.5, the horizon effect).

Run from the repository root: python docs/report/figures/make_horizon.py
Needs python-chess and rsvg-convert (librsvg).
"""
import subprocess
import tempfile

import chess
import chess.svg

FEN = "6k1/8/4p3/3p4/8/8/8/3Q2K1 w - - 0 1"     # demo case E6
ARROWS = [(chess.D1, chess.D5), (chess.E6, chess.D5)]   # Qxd5?, then exd5

svg = chess.svg.board(chess.Board(FEN), arrows=ARROWS, size=360, coordinates=True)
with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as f:
    f.write(svg)
subprocess.run(["rsvg-convert", "-f", "pdf", "-o", "docs/report/figures/horizon.pdf", f.name],
               check=True)
