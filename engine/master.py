"""Level 4 (Master): alpha-beta + quiescence search + PeSTO evaluation (owner: Hưng).

Plan, Sections 8.3-8.8. The same search as Level 3 (engine/alphabeta.py): negamax
alpha-beta, MVV-LVA move ordering, iterative deepening. Two things are new:

- Quiescence search (Section 8.7): at depth 0, keep searching captures until the
  position is quiet, so the engine does not stop in the middle of an exchange
  (the "horizon effect"). In check, every escape is searched instead.
- PeSTO evaluation (engine/evaluation/pesto.py): middlegame and endgame tables,
  blended by game phase.

The transposition table (Section 8.6) is not used yet: the plan allows Level 4 without
it, and it is the part with the most bugs. stats["tt_hits"] stays 0.
"""
import time

import chess

from engine.evaluation.pesto import evaluate
from engine.ordering import move_score, order_moves
from game.interface import (INF, MATE, Limits, SearchTimeout, is_terminal,
                            new_stats)

MAX_PLY = 64                              # safety stop for very long capture chains


def _evaluate_side_to_move(board):
    score = evaluate(board)
    return score if board.turn == chess.WHITE else -score


def _order_captures(board):
    """Captures only, best first (MVV-LVA): most valuable victim, cheapest attacker."""
    return sorted(board.generate_legal_captures(),
                  key=lambda m: move_score(board, m), reverse=True)


def _quiescence(board, alpha, beta, ply, stats, limits):
    """Score for the side to move, searching captures only (all escapes when in check)."""
    stats["qnodes"] += 1
    if limits is not None:
        limits.check(stats)
    if ply >= MAX_PLY:
        return _evaluate_side_to_move(board)

    if board.is_check():
        moves = order_moves(board)        # in check: no stand pat, try every escape
        if not moves:
            return -(MATE - ply)          # checkmated
    else:
        stand_pat = _evaluate_side_to_move(board)   # the score if we stop capturing here
        if stand_pat >= beta:
            return beta
        alpha = max(alpha, stand_pat)
        moves = _order_captures(board)

    for move in moves:
        board.push(move)
        score = -_quiescence(board, -beta, -alpha, ply + 1, stats, limits)
        board.pop()
        if score >= beta:
            return beta
        alpha = max(alpha, score)
    return alpha


def _negamax(board, depth, alpha, beta, ply, stats, limits):
    """Score of the position for the side to move."""
    if depth == 0 and not is_terminal(board, ply):
        return _quiescence(board, alpha, beta, ply, stats, limits)   # counted as a qnode

    stats["nodes"] += 1
    if limits is not None:
        limits.check(stats)               # raises SearchTimeout at the limit
    if is_terminal(board, ply):
        return -(MATE - ply) if board.is_checkmate() else 0

    best = -INF
    for move in order_moves(board):
        board.push(move)
        score = -_negamax(board, depth - 1, -beta, -alpha, ply + 1, stats, limits)
        board.pop()
        if score > best:
            best = score
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break                         # cut-off: the opponent will avoid this line
    return best


def _search_root(board, depth, stats, limits, first_move=None):
    """Best move and its score (side to move) at a fixed depth."""
    stats["nodes"] += 1
    moves = order_moves(board, first_move)
    best_move, best_score = moves[0], -INF
    alpha, beta = -INF, INF
    for move in moves:
        board.push(move)
        score = -_negamax(board, depth - 1, -beta, -alpha, 1, stats, limits)
        board.pop()
        if score > best_score:
            best_move, best_score = move, score
        alpha = max(alpha, best_score)
    return best_move, best_score


def search_fixed_depth(board, depth):
    """One search at exactly this depth, no limits (for experiments).

    Returns (move, score from White's point of view, stats).
    """
    start = time.perf_counter()
    stats = new_stats()
    board = board.copy()
    if board.is_game_over():
        return None, 0, stats
    move, score = _search_root(board, depth, stats, None)
    white_score = score if board.turn == chess.WHITE else -score
    stats.update(depth=depth, score=white_score, time=time.perf_counter() - start)
    return move, white_score, stats


def search(board, time_limit=None, depth=None, node_limit=None):
    """Shared engine interface (game/interface.py).

    time_limit: seconds per move (UI); node_limit: node budget, counting quiescence
    nodes (experiments); depth: maximum depth. With no limit at all, searches to depth 4.
    """
    start = time.perf_counter()
    stats = new_stats()
    board = board.copy()                  # an aborted search must not touch the game board
    if board.is_game_over():
        stats["time"] = time.perf_counter() - start
        return None, stats

    if time_limit is None and node_limit is None and depth is None:
        depth = 4
    white_to_move = board.turn == chess.WHITE   # read now: a timeout leaves moves pushed
    limits = Limits(time_limit, node_limit)
    best_move = order_moves(board)[0]     # always have a move, even if depth 1 is cut
    best_score = 0
    current = 1
    while depth is None or current <= depth:
        try:
            best_move, best_score = _search_root(board, current, stats, limits,
                                                 first_move=best_move)
            stats["depth"] = current
        except SearchTimeout:
            break                         # this depth did not finish: keep the last one
        if abs(best_score) >= MATE - 100:
            break                         # a forced mate was found: no need to go deeper
        if not limits.deeper_ok(stats):
            break
        current += 1

    stats["score"] = best_score if white_to_move else -best_score
    stats["time"] = time.perf_counter() - start
    return best_move, stats
