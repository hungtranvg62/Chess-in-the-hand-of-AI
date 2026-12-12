"""Checks only for Level 4 (the shared engine rules are in test_engine_contract.py)."""
import chess
import pytest

from engine import alphabeta, master

# White can take the pawn on d5 with the queen, but the pawn on e6 takes back.
QUEEN_TRAP = "6k1/8/4p3/3p4/8/8/8/3Q2K1 w - - 0 1"


def test_quiescence_avoids_the_horizon_effect():
    board = chess.Board(QUEEN_TRAP)
    trap = board.parse_san("Qxd5")
    # Level 3 at depth 1 stops right after Qxd5 and does not see exd5 (horizon effect).
    assert alphabeta.search(board, depth=1)[0] == trap
    # Level 4 keeps searching captures, so it sees that the queen is lost.
    move, stats = master.search(board, depth=1)
    assert move != trap
    assert stats["qnodes"] > 0


@pytest.mark.parametrize("fen, best", [
    ("6k1/5ppp/8/8/8/8/8/R3K3 w - - 0 1", "Ra8#"),          # mate in 1
    ("r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4", "Qxf7#"),
])
def test_finds_mate_in_one(fen, best):
    board = chess.Board(fen)
    move, stats = master.search(board, depth=2)
    assert board.san(move) == best
    assert stats["score"] == master.MATE - 1


def test_mate_score_has_the_right_sign_for_black():
    board = chess.Board("r3k3/8/8/8/8/8/5PPP/6K1 b - - 0 1")    # Black: Ra1#
    move, stats = master.search(board, depth=2)
    assert board.san(move) == "Ra1#"
    assert stats["score"] == -(master.MATE - 1)             # good for Black = negative


def test_node_budget_counts_quiescence_nodes():
    board = chess.Board("r1bqk2r/1pppbppp/p1n2n2/4p3/B3P3/5N2/PPPP1PPP/RNBQ1RK1 w kq - 4 6")
    _, stats = master.search(board, node_limit=3000)
    assert stats["nodes"] + stats["qnodes"] <= 3000
