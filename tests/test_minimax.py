"""Unit tests for Level 2 (Medium): plain minimax."""

import chess

from engine.minimax import search
from game.interface import MATE
from tests.test_alphabeta import plain_minimax


def test_mate_in_one():
    board = chess.Board("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1")
    move, stats = search(board, depth=3)
    assert move == chess.Move.from_uci("a1a8")
    assert stats["score"] == MATE - 1


def test_black_takes_free_queen():
    board = chess.Board("4k3/8/8/4p3/3Q4/8/8/4K3 b - - 0 1")
    move, _ = search(board, depth=3)
    assert move == chess.Move.from_uci("e5d4")


def test_same_score_as_plain_minimax_at_depth_2():
    board = chess.Board()
    _, stats = search(board, depth=2)
    assert stats["score"] == plain_minimax(board.copy(), 2)


def test_king_vs_king_returns_none():
    board = chess.Board("8/8/4k3/8/8/4K3/8/8 w - - 0 1")
    move, _ = search(board, depth=3)
    assert move is None


def test_root_position_is_counted_as_node():
    board = chess.Board()
    _, stats = search(board, depth=1)
    assert stats["nodes"] == 21