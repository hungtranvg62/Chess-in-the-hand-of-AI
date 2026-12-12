"""Tournament: engines play each other from a list of openings (owner: Hưng).

Plan, Sections 11-12. Used for Experiments 3 (evaluations), 4 (levels) and 6 (Level 4 parts).

Every pair of engines plays every opening twice, once with each colour. Each engine gets
a node budget per move, not seconds, so the results are the same on every laptop and
games can run in parallel. Games that are clearly decided are stopped early
(adjudication). Every finished game is written at once to a CSV and a PGN file in
results/, so a long run that stops halfway keeps its games.

Examples:
    python -m benchmark.run_tournament alphabeta master
    python -m benchmark.run_tournament greedy minimax alphabeta master --workers 8
    python -m benchmark.run_tournament alphabeta master --max-openings 2 --workers 1
    python -m benchmark.run_tournament alphabeta master --limit master=nodes:30000
    python -m benchmark.run_tournament alphabeta_quiescence alphabeta_pesto master --vs alphabeta
"""
from __future__ import annotations

import argparse
import csv
import itertools
import math
import os
import random
import statistics
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path

import chess

from benchmark.run_match import load_engine
from game.game import EnginePlayer, play_game
from game.openings import DEFAULT_PATH, load_openings

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"

# Limits per move. The node budgets give about 2 s per move on the pilot laptop
# (plan, Section 12: 26,000 nodes for Level 3, 40,000 for Level 4 counting quiescence
# nodes). Measured on our code 2026-12-11: Level 3 about 13,000 nodes/s,
# Level 4 about 20,000-25,000 nodes/s. Change them with --limit.
DEFAULT_LIMITS = {
    "random_player": {},
    "greedy": {},                          # Level 1 looks one move ahead: no limit needed
    "minimax": {"depth": 3},               # Level 2: fixed depth 3 (plan, Section 7)
    "alphabeta": {"node_limit": 26_000},   # Level 3
    "master": {"node_limit": 40_000},      # Level 4
    # Versions for Experiments 3 and 6: the budget of the code they come from.
    "alphabeta_material": {"node_limit": 26_000},     # Level 3 search + material
    "alphabeta_pesto": {"node_limit": 26_000},        # Level 3 search + PeSTO
    "alphabeta_quiescence": {"node_limit": 40_000},   # Level 4 code + Simplified
}

# Adjudication (plan, Section 12): stop a game early when the result is clear.
MATERIAL = {chess.PAWN: 100, chess.KNIGHT: 300, chess.BISHOP: 300,
            chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}
WIN_MARGIN = 600        # 6 pawns ahead ...
WIN_PLIES = 6           # ... for 6 half-moves in a row = win
LAST_PLY = 160          # at 160 half-moves:
LAST_MARGIN = 300       # 3 pawns ahead = win, otherwise draw

CSV_FIELDS = ["game", "opening_id", "opening", "white", "black", "result", "reason",
              "plies", "white_depth", "black_depth", "white_nodes", "black_nodes",
              "white_time", "black_time", "seconds"]


def material(board: chess.Board) -> int:
    """Material balance in centipawns, White minus Black."""
    score = 0
    for piece in board.piece_map().values():
        value = MATERIAL[piece.piece_type]
        score += value if piece.color == chess.WHITE else -value
    return score


class Adjudicator:
    """Decides a game early. play_game() calls it once after every move."""

    def __init__(self):
        self.plies = 0
        self.leader = None                 # chess.WHITE, chess.BLACK or None
        self.streak = 0

    def __call__(self, board: chess.Board) -> str | None:
        self.plies += 1
        if board.is_game_over() or board.is_repetition(3) or board.halfmove_clock >= 100:
            return None                    # the real result is known: let the game end it
        balance = material(board)
        leader = (chess.WHITE if balance >= WIN_MARGIN
                  else chess.BLACK if balance <= -WIN_MARGIN else None)
        if leader is not None and leader == self.leader:
            self.streak += 1
        else:
            self.leader, self.streak = leader, (1 if leader is not None else 0)
        if self.streak >= WIN_PLIES:
            return "1-0" if self.leader == chess.WHITE else "0-1"
        if self.plies >= LAST_PLY:
            if balance >= LAST_MARGIN:
                return "1-0"
            if balance <= -LAST_MARGIN:
                return "0-1"
            return "1/2-1/2"
        return None


@dataclass
class Job:
    """One game to play. Only plain data, so it can be sent to another process."""
    game: int
    opening_id: int
    opening: str
    white: str
    black: str
    white_limits: dict = field(default_factory=dict)
    black_limits: dict = field(default_factory=dict)
    seed: int = 1
    adjudicate: bool = True


def make_schedule(engines: list[str], openings: list[str], limits: dict,
                  seed: int = 1, adjudicate: bool = True, vs: str | None = None) -> list[Job]:
    """Every pair of engines, every opening, both colours.

    With vs, only the pairs (engine, vs): each engine plays that one opponent
    (Experiment 6: each version of Level 4 against Level 3).
    """
    if vs is None:
        pairs = list(itertools.combinations(engines, 2))
    else:
        pairs = [(name, vs) for name in engines if name != vs]
    jobs = []
    for first, second in pairs:
        for opening_id, opening in enumerate(openings, start=1):
            for white, black in ((first, second), (second, first)):
                jobs.append(Job(len(jobs) + 1, opening_id, opening, white, black,
                                limits[white], limits[black], seed, adjudicate))
    return jobs


def _averages(stats: list[dict], start: int) -> tuple[float, float, float]:
    """Average depth, nodes (with quiescence nodes) and time of every second move."""
    own = stats[start::2]
    if not own:
        return 0.0, 0.0, 0.0
    count = len(own)
    return (sum(s["depth"] for s in own) / count,
            sum(s["nodes"] + s["qnodes"] for s in own) / count,
            sum(s["time"] for s in own) / count)


def play_job(job: Job) -> tuple[dict, str]:
    """Play one game; returns its CSV row and its PGN text."""
    random.seed(job.seed * 100_003 + job.game)   # Level 1's random choice can be replayed
    white = EnginePlayer(load_engine(job.white), job.white, **job.white_limits)
    black = EnginePlayer(load_engine(job.black), job.black, **job.black_limits)
    begin = time.perf_counter()
    if job.adjudicate:
        record = play_game(white, black, start=job.opening, max_plies=LAST_PLY + 10,
                           adjudicate=Adjudicator())
    else:
        record = play_game(white, black, start=job.opening, max_plies=300)
    seconds = time.perf_counter() - begin

    # An opening can end with White or Black to move: find who made the first engine move.
    board = chess.Board()
    for san in job.opening.split():
        board.push_san(san)
    white_first = 0 if board.turn == chess.WHITE else 1
    white_avg = _averages(record.stats, white_first)
    black_avg = _averages(record.stats, 1 - white_first)
    row = {"game": job.game, "opening_id": job.opening_id, "opening": job.opening,
           "white": job.white, "black": job.black, "result": record.result,
           "reason": record.reason, "plies": len(record.stats),
           "white_depth": round(white_avg[0], 2), "black_depth": round(black_avg[0], 2),
           "white_nodes": round(white_avg[1]), "black_nodes": round(black_avg[1]),
           "white_time": round(white_avg[2], 3), "black_time": round(black_avg[2], 3),
           "seconds": round(seconds, 1)}
    pgn = record.pgn.replace('[Event "?"]', f'[Event "Tournament game {job.game}"]', 1)
    pgn = pgn.replace('[Round "?"]', f'[Round "{job.game}"]', 1)
    return row, pgn


def points(row: dict, engine: str) -> float | None:
    """1, 0.5 or 0 points for `engine` in this game; None if it did not play."""
    if engine not in (row["white"], row["black"]):
        return None
    if row["result"] == "1/2-1/2":
        return 0.5
    white_won = row["result"] == "1-0"
    return 1.0 if white_won == (row["white"] == engine) else 0.0


def elo_difference(score: float) -> float:
    """Elo difference from a match score between 0 and 1 (plan, Section 11)."""
    if score <= 0:
        return -math.inf
    if score >= 1:
        return math.inf
    return -400 * math.log10(1 / score - 1)


def elo_with_interval(results: list[float]) -> tuple[float, float, float]:
    """Elo difference and its 95% confidence interval, from per-game points.

    The interval uses the standard error of the mean score (normal approximation).
    With few games it is wide; at 0% or 100% the formula gives infinity (plan, Section 11).
    """
    n = len(results)
    mean = sum(results) / n
    variance = sum((x - mean) ** 2 for x in results) / (n - 1) if n > 1 else 0.0
    margin = 1.96 * math.sqrt(variance / n)
    return (elo_difference(mean), elo_difference(mean - margin),
            elo_difference(mean + margin))


def summary(rows: list[dict], engines: list[str]) -> list[str]:
    """Text lines: one per pair of engines, then the median depth of each engine."""
    lines = []
    for first, second in itertools.combinations(engines, 2):
        games = [r for r in rows if {r["white"], r["black"]} == {first, second}]
        if not games:
            continue
        results = [points(r, first) for r in games]
        wins, draws = results.count(1.0), results.count(0.5)
        losses = len(results) - wins - draws
        elo, low, high = elo_with_interval(results)
        lines.append(f"{first} vs {second}: +{wins} ={draws} -{losses}, "
                     f"score {sum(results) / len(results):.1%}, "
                     f"Elo {elo:+.0f} (95% CI {low:+.0f} to {high:+.0f})")
    for engine in engines:
        depths = [r["white_depth"] if r["white"] == engine else r["black_depth"]
                  for r in rows if engine in (r["white"], r["black"])]
        if depths:
            # median over games: one forced draw can give a huge depth (see analyze.py)
            lines.append(f"{engine}: median depth {statistics.median(depths):.2f}")
    return lines


def parse_limits(engines: list[str], options: list[str]) -> dict:
    """Default limits, changed by --limit ENGINE=KIND:VALUE (KIND = nodes, depth or time)."""
    limits = {name: dict(DEFAULT_LIMITS.get(name, {"node_limit": 26_000})) for name in engines}
    keys = {"nodes": "node_limit", "depth": "depth", "time": "time_limit"}
    for option in options:
        try:
            name, rest = option.split("=", 1)
            kind, value = rest.split(":", 1)
            key = keys[kind]
        except (ValueError, KeyError):
            raise SystemExit(f"bad --limit '{option}': use ENGINE=nodes:N, depth:N or time:S")
        if name not in limits:
            raise SystemExit(f"--limit for '{name}', which is not in this tournament")
        limits[name] = {key: float(value) if kind == "time" else int(value)}
    return limits


def run(jobs: list[Job], workers: int, csv_path: Path, pgn_path: Path,
        on_game=None) -> list[dict]:
    """Play all jobs; every finished game is saved at once."""
    rows, failed = [], []
    with open(csv_path, "w", newline="", encoding="utf-8") as csv_file, \
            open(pgn_path, "w", encoding="utf-8") as pgn_file:
        writer = csv.DictWriter(csv_file, fieldnames=CSV_FIELDS)
        writer.writeheader()

        def save(row, pgn):
            writer.writerow(row)
            pgn_file.write(pgn + "\n\n")
            csv_file.flush()
            pgn_file.flush()
            rows.append(row)
            if on_game:
                on_game(len(rows), len(jobs), row)

        if workers <= 1:
            for job in jobs:
                save(*play_job(job))
        else:
            with ProcessPoolExecutor(max_workers=workers) as pool:
                futures = {pool.submit(play_job, job): job for job in jobs}
                for future in as_completed(futures):
                    try:
                        save(*future.result())
                    except Exception as error:   # one broken game must not stop a long run
                        job = futures[future]
                        failed.append(job.game)
                        print(f"Game {job.game} ({job.white} - {job.black}, "
                              f"opening {job.opening_id}) failed: {error!r}", flush=True)
    if failed:
        print(f"{len(failed)} game(s) failed and are not in the results: {sorted(failed)}")
    rows.sort(key=lambda row: row["game"])
    return rows


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Round-robin tournament between engines.")
    parser.add_argument("engines", nargs="+", help="file names in engine/, e.g. alphabeta master")
    parser.add_argument("--openings", type=Path, default=DEFAULT_PATH,
                        help="opening file, one line of SAN moves per opening")
    parser.add_argument("--max-openings", type=int, help="use only the first N openings")
    parser.add_argument("--limit", action="append", default=[],
                        help="ENGINE=nodes:N, ENGINE=depth:N or ENGINE=time:S (repeatable)")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1),
                        help="games played at the same time (default: CPU cores - 1)")
    parser.add_argument("--no-adjudication", action="store_true",
                        help="play every game to the end (draw after 300 half-moves)")
    parser.add_argument("--seed", type=int, default=1, help="seed for random choices")
    parser.add_argument("--out", type=Path, default=RESULTS_DIR, help="folder for CSV and PGN")
    parser.add_argument("--vs", help="play only against this engine, e.g. alphabeta "
                        "(Experiment 6); it is added to the engines if missing")
    args = parser.parse_args(argv)
    if args.vs and args.vs not in args.engines:
        args.engines.append(args.vs)

    if len(args.engines) < 2 or len(set(args.engines)) != len(args.engines):
        raise SystemExit("give at least two different engines, each one only once")
    for name in args.engines:              # fail now, not after an hour of games
        try:
            load_engine(name)
        except (ImportError, ValueError) as error:
            raise SystemExit(f"cannot use engine '{name}': {error}")
    try:
        openings = load_openings(args.openings)[:args.max_openings]
    except FileNotFoundError:
        raise SystemExit(f"opening file not found: {args.openings} "
                         "(see issue #11), or choose one with --openings FILE")
    except ValueError as error:
        raise SystemExit(f"problem in the opening file: {error}")
    limits = parse_limits(args.engines, args.limit)
    jobs = make_schedule(args.engines, openings, limits, args.seed,
                         adjudicate=not args.no_adjudication, vs=args.vs)

    args.out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    csv_path = args.out / f"tournament_{stamp}.csv"
    pgn_path = args.out / f"tournament_{stamp}.pgn"
    print(f"{len(jobs)} games: {', '.join(args.engines)}; {len(openings)} openings x 2 colours; "
          f"{args.workers} workers" + (f"; only against {args.vs}" if args.vs else ""))
    for name in args.engines:
        print(f"  {name}: {limits[name] or 'no limit'}")

    start = time.perf_counter()

    def show(done, total, row):
        print(f"[{done}/{total}] game {row['game']}: {row['white']} - {row['black']} "
              f"{row['result']} ({row['reason']}, {row['plies']} plies, "
              f"{row['seconds']:.0f} s)", flush=True)

    rows = run(jobs, args.workers, csv_path, pgn_path, on_game=show)
    print(f"\nFinished in {(time.perf_counter() - start) / 60:.1f} min")
    for line in summary(rows, args.engines):
        print(line)
    print(f"Saved: {csv_path}\n       {pgn_path}")


if __name__ == "__main__":
    main()
