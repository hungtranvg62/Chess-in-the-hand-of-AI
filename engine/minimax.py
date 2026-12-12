"""Level 2 (Medium): minimax (owner: Tuấn)."""

import chess
from game.interface import (
    INF,
    Limits,
    SearchTimeout,
    is_terminal,
    new_stats,
    terminal_score,
)
from engine.evaluation.simplified import evaluate


def search(
    board: chess.Board,
    time_limit: float | None = None,
    depth: int | None = None,
    node_limit: int | None = None,
) -> tuple[chess.Move | None, dict]:
    """Hàm tìm kiếm sử dụng Plain Minimax (cố định độ sâu mặc định là 3)."""
    board = board.copy()
    stats = new_stats()
    limits = Limits(time_limit, node_limit)

    if board.is_game_over():
        return None, stats

    target_depth = depth if depth is not None else 3
    stats["depth"] = target_depth

    legal_moves = list(board.legal_moves)
    if not legal_moves:
        return None, stats

    best_move = legal_moves[0]
    is_maximizing = board.turn == chess.WHITE
    best_score = -INF if is_maximizing else INF

    stats["nodes"] += 1

    try:
        for move in legal_moves:
            board.push(move)
            try:
                score = _minimax(
                    board, target_depth - 1, limits, stats, not is_maximizing, 1
                )
            finally:
                board.pop()

            if is_maximizing:
                if score > best_score:
                    best_score = score
                    best_move = move
            else:
                if score < best_score:
                    best_score = score
                    best_move = move

        stats["score"] = best_score

    except SearchTimeout:
        if best_score not in (-INF, INF):
            stats["score"] = best_score

    stats["time"] = limits.elapsed()
    return best_move, stats


def _minimax(
    board: chess.Board,
    depth: int,
    limits: Limits,
    stats: dict,
    is_maximizing: bool,
    ply: int,
) -> int:
    """Hàm đệ quy Minimax cơ bản (Plain Minimax)."""
    stats["nodes"] += 1
    limits.check(stats)

    if is_terminal(board, ply):
        return terminal_score(board, ply)

    if depth == 0:
        return evaluate(board)

    if is_maximizing:
        max_score = -INF
        for move in board.legal_moves:
            board.push(move)
            try:
                score = _minimax(board, depth - 1, limits, stats, False, ply + 1)
            finally:
                board.pop()
            if score > max_score:
                max_score = score
        return max_score
    else:
        min_score = INF
        for move in board.legal_moves:
            board.push(move)
            try:
                score = _minimax(board, depth - 1, limits, stats, True, ply + 1)
            finally:
                board.pop()
            if score < min_score:
                min_score = score
        return min_score