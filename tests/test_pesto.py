"""Checks only for PeSTO (the general checks are in test_evaluation.py).

The king tests check the direction of the tables and the phase blend: the plan says to
test with a pawn or a king, because a knight table looks almost the same upside down
(plan, Section 9.5).
"""
import chess
import pytest

from engine.evaluation import pesto

MIDDLEGAME = "r1bqk2r/1pppbppp/p1n2n2/4p3/B3P3/5N2/PPPP1PPP/RNBQ1RK1 w kq - 4 6"


def move_white_king(fen, to_square):
    board = chess.Board(fen)
    board.remove_piece_at(board.king(chess.WHITE))
    board.set_piece_at(to_square, chess.Piece(chess.KING, chess.WHITE))
    return board


@pytest.mark.parametrize("name", [f"{phase}_{piece}_TABLE" for phase in ("MG", "EG")
                                  for piece in ("PAWN", "KNIGHT", "BISHOP",
                                                "ROOK", "QUEEN", "KING")])
def test_every_table_has_64_values(name):
    assert len(getattr(pesto, name)) == 64


def test_king_hides_in_the_middlegame():
    castled = move_white_king(MIDDLEGAME, chess.G1)
    centre = move_white_king(MIDDLEGAME, chess.E4)
    assert pesto.evaluate(castled) > pesto.evaluate(centre)


def test_king_walks_to_the_centre_in_the_endgame():
    only_pawns = "4k3/pppp4/8/8/8/8/PPPP4/6K1 w - - 0 1"     # phase 0: endgame tables only
    corner = move_white_king(only_pawns, chess.H1)
    centre = move_white_king(only_pawns, chess.E4)
    assert pesto.evaluate(centre) > pesto.evaluate(corner)


def test_phase_blend_by_hand():
    # White Qd1 + Ke1 against Black Ke8. The kings stand on mirrored squares, so they
    # cancel. Only the queen is left: phase = 4 (out of 24), so the score is
    # 4/24 middlegame + 20/24 endgame. In the tables (rank 8 first) d1 is index 59.
    board = chess.Board("4k3/8/8/8/8/8/8/3QK3 w - - 0 1")
    mg = pesto.MG_VALUE[4] + pesto.MG_QUEEN_TABLE[59]
    eg = pesto.EG_VALUE[4] + pesto.EG_QUEEN_TABLE[59]
    assert pesto.evaluate(board) == (mg * 4 + eg * 20) // 24
