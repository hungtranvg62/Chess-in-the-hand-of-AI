"""Experiment 5: WAC puzzles (owner: Harry).

Plan, Section 12: each engine searches the first 50 "Win At Chess" positions with the same
limits as in the tournaments, and a puzzle is solved when the move played is one of the
best moves (bm) given in the EPD file.

Puzzle file: data/wac.epd = WAC.001 to WAC.050, the first 50 lines, unchanged, of
"wacnew.epd" (Win At Chess, revised version with some extra accepted moves) from the Arasan
chess engine repository: https://github.com/jdart1/arasan-chess/blob/master/tests/wacnew.epd
(the file last changed in Arasan commit 207a883, 2013-05-13).
Original test suite: Fred Reinfeld, "Win at Chess" (1958).

Usage (from the repository root):

    python -m benchmark.run_puzzles greedy minimax alphabeta master
    python -m benchmark.run_puzzles alphabeta master --limit master=nodes:80000

Writes results/puzzles_<date-time>.csv, one row per puzzle and engine:
    puzzle_id, engine, node_limit, best_moves, move_played, solved, depth, nodes, time
best_moves and move_played are in SAN; nodes count quiescence nodes too, as in
run_tournament.py.
"""
from __future__ import annotations

import argparse
import csv
import inspect
import os
import random
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import chess

from benchmark.run_match import load_engine
from benchmark.run_tournament import parse_limits

ROOT = Path(__file__).resolve().parent.parent
PUZZLES_PATH = ROOT / "data" / "wac.epd"
RESULTS_DIR = ROOT / "results"
CSV_FIELDS = ["puzzle_id", "engine", "node_limit", "best_moves", "move_played", "solved",
              "depth", "nodes", "time"]


def load_puzzles(path: Path = PUZZLES_PATH) -> list[tuple[str, str, list[str]]]:
    """(puzzle id, FEN, best moves in SAN) for every line of an EPD file with a bm operation."""
    puzzles = []
    with open(path, encoding="utf-8") as file:
        for number, line in enumerate(file, 1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            board = chess.Board()
            try:
                ops = board.set_epd(line)
            except ValueError as error:
                raise ValueError(f"{path}, line {number}: {error}") from None
            if not ops.get("bm"):
                raise ValueError(f"{path}, line {number}: no best move (bm)")
            best = [board.san(move) for move in ops["bm"]]
            puzzles.append((str(ops.get("id", f"line-{number}")), board.fen(), best))
    return puzzles


def is_solved(board: chess.Board, move: chess.Move | None, best_moves: list[str]) -> bool:
    """True when the move played is one of the best moves (compared as moves, not text)."""
    if move is None:
        return False
    return move in {board.parse_san(san) for san in best_moves}


def solve(job: tuple) -> dict:
    """Search one puzzle with one engine; returns its CSV row."""
    puzzle_id, fen, best_moves, engine, limits, seed = job
    search = load_engine(engine)
    board = chess.Board(fen)
    extra = {}
    if "rng" in inspect.signature(search).parameters:     # Level 1 breaks ties at random
        extra["rng"] = random.Random(seed)
    begin = time.perf_counter()
    move, stats = search(board.copy(), **limits, **extra)
    seconds = time.perf_counter() - begin
    return {"puzzle_id": puzzle_id, "engine": engine,
            "node_limit": limits.get("node_limit", ""),
            "best_moves": " ".join(best_moves),
            "move_played": board.san(move) if move else "",
            "solved": is_solved(board, move, best_moves),
            "depth": stats.get("depth", 0),
            "nodes": stats.get("nodes", 0) + stats.get("qnodes", 0),
            "time": round(seconds, 3)}


def run(puzzles, engines, limits, workers, csv_path: Path, seed=1) -> list[dict]:
    jobs = [(pid, fen, best, engine, limits[engine], seed + i)
            for engine in engines for i, (pid, fen, best) in enumerate(puzzles)]
    rows = []
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDS)
        writer.writeheader()
        if workers > 1:
            pool = ProcessPoolExecutor(workers)
            results = pool.map(solve, jobs, chunksize=1)
        else:
            pool, results = None, map(solve, jobs)
        try:
            for done, row in enumerate(results, 1):
                writer.writerow(row)
                file.flush()
                rows.append(row)
                mark = "solved" if row["solved"] else f"played {row['move_played']}"
                print(f"[{done}/{len(jobs)}] {row['engine']} {row['puzzle_id']}: {mark} "
                      f"(best {row['best_moves']}, depth {row['depth']}, {row['time']} s)",
                      flush=True)
        finally:
            if pool:
                pool.shutdown()
    return rows


def summary(rows: list[dict], engines: list[str]) -> list[str]:
    lines = []
    for engine in engines:
        own = [r for r in rows if r["engine"] == engine]
        solved = sum(1 for r in own if r["solved"])
        lines.append(f"{engine}: {solved}/{len(own)} solved")
    return lines


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Experiment 5: WAC puzzles solved per engine.")
    parser.add_argument("engines", nargs="+", help="file names in engine/, e.g. alphabeta master")
    parser.add_argument("--puzzles", type=Path, default=PUZZLES_PATH, help="EPD file")
    parser.add_argument("--limit", action="append", default=[],
                        help="ENGINE=nodes:N, ENGINE=depth:N or ENGINE=time:S (repeatable)")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1),
                        help="puzzles searched at the same time (default: CPU cores - 1)")
    parser.add_argument("--seed", type=int, default=1, help="seed for Level 1's random choices")
    parser.add_argument("--out", type=Path, default=RESULTS_DIR, help="folder for the CSV file")
    args = parser.parse_args(argv)

    if len(set(args.engines)) != len(args.engines):
        raise SystemExit("give each engine only once")
    for name in args.engines:
        try:
            load_engine(name)
        except (ImportError, ValueError) as error:
            raise SystemExit(f"cannot use engine '{name}': {error}")
    try:
        puzzles = load_puzzles(args.puzzles)
    except FileNotFoundError:
        raise SystemExit(f"puzzle file not found: {args.puzzles}")
    except ValueError as error:
        raise SystemExit(f"problem in the puzzle file: {error}")
    limits = parse_limits(args.engines, args.limit)

    csv_path = args.out / f"puzzles_{time.strftime('%Y%m%d-%H%M%S')}.csv"
    print(f"{len(puzzles)} puzzles x {len(args.engines)} engines, {args.workers} workers")
    for name in args.engines:
        print(f"  {name}: {limits[name] or 'no limit'}")
    start = time.perf_counter()
    rows = run(puzzles, args.engines, limits, args.workers, csv_path, args.seed)
    print(f"\nDone in {time.perf_counter() - start:.0f} s. Saved {csv_path}")
    for line in summary(rows, args.engines):
        print("  " + line)


if __name__ == "__main__":
    main()
