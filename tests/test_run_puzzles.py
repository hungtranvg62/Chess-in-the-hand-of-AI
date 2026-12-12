"""Tests for benchmark/run_puzzles.py, Experiment 5 (owner: Harry). Small and fast."""
import csv

import chess
import pandas as pd
import pytest

from benchmark import analyze
from benchmark import run_puzzles as rp

TINY_EPD = (
    '6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - bm Ra8#; id "mate-1";\n'
    '# a comment line\n'
    '\n'
    'r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - bm Bb5 Bc4; id "two-best";\n'
)


@pytest.fixture
def tiny(tmp_path):
    path = tmp_path / "tiny.epd"
    path.write_text(TINY_EPD, encoding="utf-8")
    return path


def test_load_puzzles_reads_id_fen_and_best_moves(tiny):
    puzzles = rp.load_puzzles(tiny)
    assert [p[0] for p in puzzles] == ["mate-1", "two-best"]
    assert puzzles[0][2] == ["Ra8#"]
    assert puzzles[1][2] == ["Bb5", "Bc4"]
    assert chess.Board(puzzles[0][1]).is_valid()


def test_line_without_best_move_is_an_error(tmp_path):
    path = tmp_path / "bad.epd"
    path.write_text('8/8/8/8/8/8/8/K6k w - - id "x";\n', encoding="utf-8")
    with pytest.raises(ValueError, match="line 1"):
        rp.load_puzzles(path)


def test_solved_logic():
    board = chess.Board("r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3")
    best = ["Bb5", "Bc4"]
    assert rp.is_solved(board, chess.Move.from_uci("f1b5"), best)
    assert rp.is_solved(board, chess.Move.from_uci("f1c4"), best)     # any best move counts
    assert not rp.is_solved(board, chess.Move.from_uci("d2d4"), best)
    assert not rp.is_solved(board, None, best)


def test_wac_file_has_the_first_50_puzzles():
    puzzles = rp.load_puzzles()
    assert [p[0] for p in puzzles] == [f"WAC.{i:03d}" for i in range(1, 51)]


def test_csv_columns_and_analyze_reads_it(tiny, tmp_path):
    puzzles = rp.load_puzzles(tiny)
    limits = {"greedy": {}, "alphabeta": {"node_limit": 2_000}}
    out = tmp_path / "puzzles_test.csv"
    rows = rp.run(puzzles, ["greedy", "alphabeta"], limits, workers=1, csv_path=out)

    with open(out, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        assert reader.fieldnames == rp.CSV_FIELDS
        saved = list(reader)
    assert len(saved) == 4                                  # 2 puzzles x 2 engines
    mate = {r["engine"]: r for r in rows if r["puzzle_id"] == "mate-1"}
    assert mate["greedy"]["solved"] and mate["alphabeta"]["solved"]
    assert mate["alphabeta"]["node_limit"] == 2_000
    assert rp.summary(rows, ["alphabeta"]) == ["alphabeta: 2/2 solved"]

    frame = pd.read_csv(out)
    assert analyze.kind_of(frame) == "puzzles"
    folder = tmp_path / "analysis"
    folder.mkdir()
    lines = analyze.analyze_puzzles(frame, folder)
    assert len(lines) == 2
