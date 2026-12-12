"""Load the opening list from data/openings.txt (owner: Hưng).

File format (issue #11): one opening per line, in normal chess notation (SAN) from the
start position, for example

    e4 e5 Nf3 Nc6 Bb5 a6

Empty lines and lines that start with # are skipped. Every line is played on a board
when it is loaded, so a typo stops the program at once with its line number.

Why openings: our engines are deterministic, so two engines would play the same game
again and again from the start position (plan, Section 12, "Why different openings?").
"""
from __future__ import annotations

from pathlib import Path

import chess

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "openings.txt"


def load_openings(path: str | Path = DEFAULT_PATH) -> list[str]:
    """All openings in the file, as SAN move strings."""
    path = Path(path)
    openings = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        board = chess.Board()
        try:
            for san in line.split():
                board.push_san(san)          # raises ValueError on an illegal move
        except ValueError as error:
            raise ValueError(f"{path.name}, line {number}: {error}") from error
        if board.is_game_over():
            raise ValueError(f"{path.name}, line {number}: the game is already over")
        if line in openings:
            raise ValueError(f"{path.name}, line {number}: the same opening twice")
        openings.append(line)
    if not openings:
        raise ValueError(f"{path.name}: no openings found")
    return openings
