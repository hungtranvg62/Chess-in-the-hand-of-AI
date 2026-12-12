"""Experiments 1 and 2: correctness and search efficiency (owner: Dominique).

Plan, Section 12:
- Experiment 1 (correctness): minimax and alpha-beta on 50 positions, same depth (1-4),
  same evaluation. Alpha-beta must give the same score in 100% of cases (the move may
  differ when two moves have the same score).
- Experiment 2 (search efficiency): same evaluation, depth 1-4, four searches:
  minimax / alpha-beta without ordering / alpha-beta + ordering / + transposition table.
  Metrics: nodes, time, effective branching factor b* (slide 31).

Every search uses the Simplified evaluation and the same terminal rules
(game/interface.py: is_terminal, mate = MATE - ply, repetition = draw).
Node counting is the same for all four: the root plus every call of the search function.

Usage (from the repository root):

    python -m benchmark.run_nodes --make-positions   # writes data/test_positions.epd
    python -m benchmark.run_nodes --workers 2        # runs, writes results/nodes.csv
    python -m benchmark.run_nodes --analyze          # tables + charts in results/

The run can be stopped and restarted: rows already in the CSV are skipped.

Notes:
- engine/minimax.py (Level 2) is not written yet, so minimax here is a reference
  minimax in this file (negamax form, no pruning). Swap it for Level 2 when it exists.
- engine/tt.py is not written yet either, so "+ TT" is a small transposition table in
  this file: fixed depth, fresh table per search, probed only at depth >= 1 so that
  leaves and repetitions are always scored exactly as in the other searches.
"""
import argparse
import csv
import os
import random
import time
from concurrent.futures import ProcessPoolExecutor

import chess

from engine import alphabeta
from engine.evaluation.simplified import evaluate
from engine.ordering import order_moves
from game.interface import INF, MATE, is_terminal, new_stats

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POSITIONS_FILE = os.path.join(ROOT, "data", "test_positions.epd")
RESULTS_DIR = os.path.join(ROOT, "results")
CSV_FILE = os.path.join(RESULTS_DIR, "nodes.csv")

ALGORITHMS = ("minimax", "alphabeta", "alphabeta_ordering", "alphabeta_ordering_tt")
LABELS = {
    "minimax": "Minimax",
    "alphabeta": "Alpha-beta (no ordering)",
    "alphabeta_ordering": "Alpha-beta + ordering",
    "alphabeta_ordering_tt": "Alpha-beta + ordering + TT",
}
DEPTHS = (1, 2, 3, 4)
# CSV format agreed by the team (one row per position, algorithm and depth)
FIELDS = ["position_id", "fen", "algorithm", "depth", "score", "move", "nodes", "time"]


def _leaf_score(board):
    """Simplified evaluation from the side to move's point of view."""
    score = evaluate(board)
    return score if board.turn == chess.WHITE else -score


# --- minimax (reference, no pruning) -----------------------------------------------

def _minimax(board, depth, ply, stats):
    stats["nodes"] += 1
    if is_terminal(board, ply):
        return -(MATE - ply) if board.is_checkmate() else 0
    if depth == 0:
        return _leaf_score(board)
    best = -INF
    for move in board.legal_moves:
        board.push(move)
        score = -_minimax(board, depth - 1, ply + 1, stats)
        board.pop()
        if score > best:
            best = score
    return best


def minimax_fixed_depth(board, depth):
    """Returns (move, score from White's point of view, stats), like alphabeta.search_fixed_depth."""
    start = time.perf_counter()
    stats = new_stats()
    board = board.copy()
    stats["nodes"] += 1                           # the root, counted as in alphabeta.py
    best_move, best = None, -INF
    for move in list(board.legal_moves):
        board.push(move)
        score = -_minimax(board, depth - 1, 1, stats)
        board.pop()
        if score > best:
            best_move, best = move, score
    white = best if board.turn == chess.WHITE else -best
    stats.update(depth=depth, score=white, time=time.perf_counter() - start)
    return best_move, white, stats


# --- alpha-beta + ordering + transposition table ------------------------------------

EXACT, LOWER, UPPER = 0, 1, 2


def _to_tt(score, ply):
    """Mate scores are stored relative to the node, not to the root."""
    if score >= MATE - 1000:
        return score + ply
    if score <= -(MATE - 1000):
        return score - ply
    return score


def _from_tt(score, ply):
    if score >= MATE - 1000:
        return score - ply
    if score <= -(MATE - 1000):
        return score + ply
    return score


def _negamax_tt(board, depth, alpha, beta, ply, stats, table):
    stats["nodes"] += 1
    if is_terminal(board, ply):
        return -(MATE - ply) if board.is_checkmate() else 0
    if depth == 0:
        return _leaf_score(board)

    key = board._transposition_key()
    entry = table.get(key)
    tt_move = None
    if entry is not None:
        e_depth, e_flag, e_score, tt_move = entry
        if e_depth >= depth:
            score = _from_tt(e_score, ply)
            if (e_flag == EXACT or (e_flag == LOWER and score >= beta)
                    or (e_flag == UPPER and score <= alpha)):
                stats["tt_hits"] += 1
                return score

    alpha_start = alpha
    best, best_move = -INF, None
    for move in order_moves(board, tt_move):
        board.push(move)
        score = -_negamax_tt(board, depth - 1, -beta, -alpha, ply + 1, stats, table)
        board.pop()
        if score > best:
            best, best_move = score, move
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break

    flag = UPPER if best <= alpha_start else LOWER if best >= beta else EXACT
    table[key] = (depth, flag, _to_tt(best, ply), best_move)
    return best


def alphabeta_tt_fixed_depth(board, depth):
    start = time.perf_counter()
    stats = new_stats()
    board = board.copy()
    table = {}
    stats["nodes"] += 1
    alpha, beta = -INF, INF
    best_move, best = None, -INF
    for move in order_moves(board):
        board.push(move)
        score = -_negamax_tt(board, depth - 1, -beta, -alpha, 1, stats, table)
        board.pop()
        if score > best:
            best_move, best = move, score
        alpha = max(alpha, best)
    white = best if board.turn == chess.WHITE else -best
    stats.update(depth=depth, score=white, time=time.perf_counter() - start)
    return best_move, white, stats


def _alphabeta_no_ordering(board, depth):
    return alphabeta.search_fixed_depth(board, depth, ordering=False)


def _alphabeta_ordering(board, depth):
    return alphabeta.search_fixed_depth(board, depth, ordering=True)


SEARCHES = {
    "minimax": minimax_fixed_depth,
    "alphabeta": _alphabeta_no_ordering,
    "alphabeta_ordering": _alphabeta_ordering,
    "alphabeta_ordering_tt": alphabeta_tt_fixed_depth,
}


# --- test positions -----------------------------------------------------------------

NAMED_POSITIONS = [
    # well-known positions (Chess Programming Wiki, perft results), phase given by hand
    ("start", chess.STARTING_FEN, "opening"),
    ("kiwipete", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
     "middlegame"),
    ("cpw-3", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", "endgame"),
    ("cpw-4", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
     "middlegame"),
    ("cpw-5", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", "middlegame"),
]


def phase_of(board, ply):
    """opening / middlegame / endgame for a position reached after `ply` half-moves.

    Endgame: at most 6 pieces other than pawns and kings. Opening: the first 16 half-moves.
    """
    pieces = sum(1 for p in board.piece_map().values()
                 if p.piece_type not in (chess.PAWN, chess.KING))
    if pieces <= 6:
        return "endgame"
    return "opening" if ply <= 16 else "middlegame"


def _real_endgame(board):
    """Both sides still have something besides the king, and at least 6 such units."""
    white = chess.popcount(board.occupied_co[chess.WHITE]) - 1
    black = chess.popcount(board.occupied_co[chess.BLACK]) - 1
    return white >= 2 and black >= 2 and white + black >= 6


def make_positions(seed=2026):
    """50 reproducible test positions: 5 well-known ones + 45 from seeded games.

    Each game mixes random moves (25%) with Level 3 at depth 1, so positions are varied
    but still look like chess. In total: 15 opening, 20 middlegame and 15 endgame
    positions, with no duplicates and no finished games.
    """
    wanted = {"opening": 15, "middlegame": 20, "endgame": 15}
    rng = random.Random(seed)
    found = {k: [] for k in wanted}
    seen = {chess.Board(fen).epd() for _, fen, _ in NAMED_POSITIONS}
    for _, _, phase in NAMED_POSITIONS:           # the named ones count towards the quotas
        wanted[phase] -= 1
    while any(len(found[k]) < wanted[k] for k in wanted):
        board = chess.Board()
        target_ply = {"opening": rng.randint(6, 16), "middlegame": rng.randint(24, 50)}
        taken = set()
        for ply in range(220):
            if board.is_game_over(claim_draw=True):
                break
            if rng.random() < 0.25 or ply < 4:
                move = rng.choice(list(board.legal_moves))
            else:
                move, _ = alphabeta.search(board, depth=1)
            board.push(move)
            ph = phase_of(board, ply + 1)
            if ph == "endgame":
                take = ph not in taken and _real_endgame(board) and rng.random() < 0.2
            else:
                take = ply + 1 == target_ply[ph]
            if (take and len(found[ph]) < wanted[ph] and not board.is_game_over()
                    and board.epd() not in seen):
                seen.add(board.epd())
                taken.add(ph)                     # at most one position per phase per game
                found[ph].append(board.fen())
    rows = list(NAMED_POSITIONS)
    for ph in ("opening", "middlegame", "endgame"):
        rows += [(f"{ph}-{i + 1:02d}", fen, ph) for i, fen in enumerate(found[ph])]
    return rows


def write_positions(path=POSITIONS_FILE):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        for name, fen, phase in make_positions():
            f.write(f'{chess.Board(fen).epd()} id "{name}"; c0 "{phase}";\n')
    return path


def load_positions(path=POSITIONS_FILE):
    rows = []
    with open(path) as f:
        for line in f:
            if line.strip():
                board = chess.Board()
                ops = board.set_epd(line)
                rows.append((ops["id"], board.fen(), ops["c0"]))
    return rows


# --- running ------------------------------------------------------------------------

def run_one(job):
    name, fen, phase, algorithm, depth = job
    board = chess.Board(fen)
    move, score, stats = SEARCHES[algorithm](board, depth)
    return {"position_id": name, "fen": fen, "algorithm": algorithm, "depth": depth,
            "score": score, "move": move.uci() if move else "", "nodes": stats["nodes"],
            "time": round(stats["time"], 4)}


def run(workers=1, depths=DEPTHS, algorithms=ALGORITHMS, path=CSV_FILE):
    positions = load_positions()
    done = set()
    if os.path.exists(path):
        with open(path) as f:
            done = {(r["position_id"], r["algorithm"], int(r["depth"]))
                    for r in csv.DictReader(f)}
    jobs = [(n, fen, ph, a, d) for d in depths for n, fen, ph in positions for a in algorithms
            if (n, a, d) not in done]
    # slowest jobs first, so the workers finish together
    jobs.sort(key=lambda j: (j[4], j[3] == "minimax"), reverse=True)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    new_file = not os.path.exists(path)
    with open(path, "a", newline="") as f, ProcessPoolExecutor(workers) as pool:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        for i, row in enumerate(pool.map(run_one, jobs, chunksize=1), 1):
            writer.writerow(row)
            f.flush()
            print(f"[{i}/{len(jobs)}] {row['position_id']} {row['algorithm']} d={row['depth']} "
                  f"nodes={row['nodes']} t={row['time']}s", flush=True)


# --- analysis -----------------------------------------------------------------------

def effective_branching_factor(nodes, depth):
    """Solve N + 1 = 1 + b + b^2 + ... + b^d for b (slide 31), by bisection."""
    def total(b):
        return sum(b ** i for i in range(depth + 1))
    low, high = 0.0, max(2.0, float(nodes))
    for _ in range(200):
        mid = (low + high) / 2
        if total(mid) < nodes + 1:
            low = mid
        else:
            high = mid
    return (low + high) / 2


def analyze(path=CSV_FILE, out_dir=RESULTS_DIR):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd

    df = pd.read_csv(path).rename(columns={"position_id": "position"})
    phases = {name: phase for name, _, phase in load_positions()}
    df["phase"] = df["position"].map(phases)
    df["b_star"] = [effective_branching_factor(n, d) for n, d in zip(df["nodes"], df["depth"])]

    # Experiment 1: does every search give the same score as minimax?
    ref = df[df["algorithm"] == "minimax"].set_index(["position", "depth"])[["score", "move"]]
    rows = []
    for algorithm in ALGORITHMS[1:]:
        sub = df[df["algorithm"] == algorithm].join(ref, on=["position", "depth"], rsuffix="_mm")
        for depth, g in sub.groupby("depth"):
            rows.append({"algorithm": LABELS[algorithm], "depth": depth, "positions": len(g),
                         "same_score": int((g["score"] == g["score_mm"]).sum()),
                         "same_move": int((g["move"] == g["move_mm"]).sum())})
    exp1 = pd.DataFrame(rows)
    exp1["same_score_%"] = (100 * exp1["same_score"] / exp1["positions"]).round(1)
    exp1["same_move_%"] = (100 * exp1["same_move"] / exp1["positions"]).round(1)
    exp1.to_csv(os.path.join(out_dir, "exp1_correctness.csv"), index=False)

    # Experiment 2: mean nodes, geometric mean nodes, mean time, mean b*
    g = df.groupby(["algorithm", "depth"])
    exp2 = pd.DataFrame({
        "nodes_mean": g["nodes"].mean().round(0),
        "nodes_geomean": g["nodes"].apply(lambda s: float(np.exp(np.log(s).mean()))).round(0),
        "time_mean_s": g["time"].mean().round(4),
        "b_star_mean": g["b_star"].mean().round(2),
    }).reset_index()
    mm = exp2[exp2["algorithm"] == "minimax"].set_index("depth")["nodes_mean"]
    exp2["nodes_vs_minimax_%"] = [round(100 * n / mm[d], 2) for n, d in
                                  zip(exp2["nodes_mean"], exp2["depth"])]
    exp2["algorithm"] = pd.Categorical(exp2["algorithm"], ALGORITHMS, ordered=True)
    exp2 = exp2.sort_values(["algorithm", "depth"])
    exp2["algorithm"] = exp2["algorithm"].astype(str).map(LABELS)
    exp2.to_csv(os.path.join(out_dir, "exp2_efficiency.csv"), index=False)

    deepest = df["depth"].max()
    by_phase = df[df["depth"] == deepest].groupby(["phase", "algorithm"])["nodes"].mean()
    by_phase.round(0).unstack()[list(ALGORITHMS)].rename(columns=LABELS).to_csv(
        os.path.join(out_dir, f"exp2_nodes_by_phase_depth{deepest}.csv"))

    colors = {"minimax": "#c0392b", "alphabeta": "#e67e22",
              "alphabeta_ordering": "#2e86c1", "alphabeta_ordering_tt": "#27ae60"}
    markers = {"minimax": "o", "alphabeta": "s", "alphabeta_ordering": "^",
               "alphabeta_ordering_tt": "D"}
    mean = df.groupby(["algorithm", "depth"])[["nodes", "time", "b_star"]].mean()
    depths = sorted(df["depth"].unique())

    for column, ylabel, title, fname, log in [
        ("nodes", "Positions searched (mean, log scale)", "Experiment 2: nodes vs depth",
         "exp2_nodes_vs_depth.png", True),
        ("time", "Time per search in seconds (mean, log scale)", "Experiment 2: time vs depth",
         "exp2_time_vs_depth.png", True),
        ("b_star", "Effective branching factor b* (mean)", "Experiment 2: effective branching factor",
         "exp2_bstar.png", False),
    ]:
        fig, ax = plt.subplots(figsize=(7, 4.5))
        for a in ALGORITHMS:
            s = mean.loc[a][column]
            ax.plot(s.index, s.values, marker=markers[a], color=colors[a], label=LABELS[a])
        if log:
            ax.set_yscale("log")
        ax.set_xticks(depths)
        ax.set_xlabel("Search depth (half-moves)")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.grid(True, which="both", alpha=0.3)
        ax.legend()
        fig.tight_layout()
        fig.savefig(os.path.join(out_dir, fname), dpi=150)
        plt.close(fig)

    print("Experiment 1 (same score as minimax):")
    print(exp1.to_string(index=False))
    print("\nExperiment 2:")
    print(exp2.to_string(index=False))
    return exp1, exp2


def main():
    parser = argparse.ArgumentParser(description="Experiments 1 and 2")
    parser.add_argument("--make-positions", action="store_true")
    parser.add_argument("--analyze", action="store_true")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--depths", type=int, nargs="+", default=list(DEPTHS))
    args = parser.parse_args()
    if args.make_positions:
        print("wrote", write_positions())
    elif args.analyze:
        analyze()
    else:
        run(workers=args.workers, depths=args.depths)


if __name__ == "__main__":
    main()
