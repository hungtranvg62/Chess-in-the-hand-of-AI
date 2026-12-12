"""Engine versions for Experiments 3 and 6 (engine/_variant.py)."""
import chess
import pytest

from benchmark.run_tournament import DEFAULT_LIMITS
from engine import alphabeta, alphabeta_material, alphabeta_pesto, alphabeta_quiescence, master
from engine.evaluation import material, pesto, simplified
from game.interface import MATE, is_terminal

TRAP = "6k1/8/4p3/3p4/8/8/8/3Q2K1 w - - 0 1"      # Qxd5? exd5 loses the queen
MATE_IN_ONE = "6k1/5ppp/8/8/8/8/8/R3K3 w - - 0 1"  # Ra8#
POSITIONS = [chess.STARTING_FEN, TRAP,
             "r1bqk2r/1pppbppp/p1n2n2/4p3/B3P3/5N2/PPPP1PPP/RNBQ1RK1 w kq - 4 6",
             "8/5pk1/4p1p1/3pP3/1b1P1P2/4BK2/6PP/8 b - - 0 40"]
LEVEL3_VERSIONS = [(alphabeta_material, material.evaluate), (alphabeta_pesto, pesto.evaluate),
                   (alphabeta, simplified.evaluate)]


def reference_minimax(board, depth, evaluate, ply=0):
    """Plain negamax without pruning: the score alpha-beta must reproduce exactly."""
    if is_terminal(board, ply):
        return -(MATE - ply) if board.is_checkmate() else 0
    if depth == 0:
        score = evaluate(board)
        return score if board.turn == chess.WHITE else -score
    best = None
    for move in board.legal_moves:
        board.push(move)
        score = -reference_minimax(board, depth - 1, evaluate, ply + 1)
        board.pop()
        best = score if best is None else max(best, score)
    return best


@pytest.mark.parametrize("fen", POSITIONS)
@pytest.mark.parametrize("engine, evaluate", LEVEL3_VERSIONS)
@pytest.mark.parametrize("depth", [1, 2])
def test_level3_versions_give_the_minimax_score_of_their_evaluation(engine, evaluate, fen, depth):
    board = chess.Board(fen)
    _, white_score, _ = engine.search_fixed_depth(board, depth)
    expected = reference_minimax(board.copy(), depth, evaluate)
    assert white_score == (expected if board.turn == chess.WHITE else -expected)


def test_real_engines_keep_their_own_evaluation():
    # Loading the versions must not change Level 3 or Level 4.
    assert alphabeta.evaluate is simplified.evaluate
    assert master.evaluate is pesto.evaluate
    assert alphabeta_material._code.evaluate is material.evaluate
    assert alphabeta_pesto._code.evaluate is pesto.evaluate
    assert alphabeta_quiescence._code.evaluate is simplified.evaluate


def test_quiescence_version_searches_captures_and_avoids_the_trap():
    board = chess.Board(TRAP)
    assert board.san(alphabeta.search_fixed_depth(board, 1)[0]) == "Qxd5"   # horizon effect
    move, _, stats = alphabeta_quiescence.search_fixed_depth(board, 1)
    assert board.san(move) != "Qxd5" and stats["qnodes"] > 0


@pytest.mark.parametrize("engine", [alphabeta_material, alphabeta_pesto, alphabeta_quiescence])
def test_finds_mate_in_one(engine):
    board = chess.Board(MATE_IN_ONE)
    move, stats = engine.search(board, node_limit=5_000)
    assert board.san(move) == "Ra8#"


def test_node_budgets_follow_the_code_they_come_from():
    assert DEFAULT_LIMITS["alphabeta_material"] == DEFAULT_LIMITS["alphabeta"]
    assert DEFAULT_LIMITS["alphabeta_pesto"] == DEFAULT_LIMITS["alphabeta"]
    assert DEFAULT_LIMITS["alphabeta_quiescence"] == DEFAULT_LIMITS["master"]
