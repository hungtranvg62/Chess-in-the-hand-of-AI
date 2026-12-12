"""Tests for benchmark/run_nodes.py, Experiments 1 and 2 (owner: Dominique).

Small and fast: the full experiment runs in benchmark/, not in CI.
"""
import chess
import pytest

from benchmark import run_nodes
from benchmark.run_nodes import (SEARCHES, effective_branching_factor,
                                 load_positions)

FAST_POSITIONS = [
    chess.STARTING_FEN,
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1",           # mate in 1: Ra8#
]


@pytest.mark.parametrize("fen", FAST_POSITIONS)
@pytest.mark.parametrize("depth", [1, 2])
def test_every_search_gives_the_minimax_score(fen, depth):
    board = chess.Board(fen)
    _, reference, _ = SEARCHES["minimax"](board, depth)
    for name in ("alphabeta", "alphabeta_ordering", "alphabeta_ordering_tt"):
        _, score, _ = SEARCHES[name](board, depth)
        assert score == reference, name


def test_pruning_never_searches_more_than_minimax():
    board = chess.Board(FAST_POSITIONS[1])
    nodes = {name: search(board, 2)[2]["nodes"] for name, search in SEARCHES.items()}
    assert nodes["alphabeta"] <= nodes["minimax"]
    assert nodes["alphabeta_ordering"] <= nodes["alphabeta"]


def test_searches_do_not_change_the_board():
    board = chess.Board(FAST_POSITIONS[1])
    fen = board.fen()
    for search in SEARCHES.values():
        search(board, 2)
        assert board.fen() == fen


def test_mate_in_one_is_found():
    board = chess.Board(FAST_POSITIONS[3])
    for search in SEARCHES.values():
        move, score, _ = search(board, 2)
        assert move == chess.Move.from_uci("a1a8")
        assert score == run_nodes.MATE - 1


def test_effective_branching_factor():
    # depth 2, b = 3: N = 3 + 9 = 12
    assert effective_branching_factor(12, 2) == pytest.approx(3, abs=1e-6)
    # depth 1: b* = N
    assert effective_branching_factor(35, 1) == pytest.approx(35, abs=1e-6)


def test_fifty_different_test_positions():
    positions = load_positions()
    assert len(positions) == 50
    assert len({fen for _, fen, _ in positions}) == 50
    assert {phase for _, _, phase in positions} == {"opening", "middlegame", "endgame"}
    for _, fen, _ in positions:
        assert not chess.Board(fen).is_game_over()
