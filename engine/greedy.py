# Owner: PLICHON Jacques (Level 1 - Easy)
import random
import time

import chess

from engine.evaluation.material import evaluate
from game.interface import INF, MATE, new_stats


def search(board, time_limit=None, depth=None, node_limit=None, rng=None):
    start = time.perf_counter()
    rng = rng or random
    board = board.copy()
    sign = 1 if board.turn == chess.WHITE else -1
    best_score, best_moves, nodes = -INF, [], 0

    for move in list(board.legal_moves):
        board.push(move)
        nodes += 1
        # Level 1 does not check stalemate on purpose (plan: Level 1 only checks mate); known weakness.
        if board.is_checkmate():
            score = MATE - 1  # mate found at ply p scores MATE - p
        else:
            score = sign * evaluate(board)
        board.pop()

        if score > best_score:
            best_score, best_moves = score, [move]
        elif score == best_score:
            best_moves.append(move)

    if not best_moves:
        # Game already over: no legal move
        move, final_score = None, 0
    else:
        move, final_score = rng.choice(best_moves), sign * best_score

    stats = new_stats()
    stats.update(nodes=nodes, depth=1, time=time.perf_counter() - start, score=final_score)
    return move, stats
