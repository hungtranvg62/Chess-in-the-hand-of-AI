"""Engine vs engine in the terminal, for quick testing (owner: Hưng).

Example:
    python -m benchmark.run_match random_player alphabeta --games 4
    python -m benchmark.run_match alphabeta master --games 2 --nodes 26000

Engine names are file names in engine/ (any module with a search() function).
The engines swap colours every game. Results are printed and all games are saved
as one PGN file in results/.

This is a quick test tool. For the report experiments, use run_tournament.py
(openings, node budgets, adjudication; plan, Section 12).
"""
from __future__ import annotations

import argparse
import importlib
import time
from dataclasses import dataclass
from pathlib import Path

from game.game import EnginePlayer, GameRecord, make_board, play_game

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"


@dataclass
class MatchGame:
    white: str
    black: str
    record: GameRecord
    seconds: float


def load_engine(name: str):
    """The search() function of engine/<name>.py."""
    module = importlib.import_module(f"engine.{name}")
    if not callable(getattr(module, "search", None)):
        raise ValueError(f"engine/{name}.py has no search() function yet")
    return module.search


def player_names(name_a: str, name_b: str) -> tuple[str, str]:
    """Names for the PGN and the results; an engine playing itself gets #1 and #2."""
    if name_a == name_b:
        return f"{name_a}#1", f"{name_b}#2"
    return name_a, name_b


def run_match(name_a: str, name_b: str, games: int = 2, start=None,
              max_plies: int = 300, on_game=None, **limits) -> list[MatchGame]:
    """Play `games` games; engine A has White in games 1, 3, 5, ...

    limits are passed to every search() call: time_limit, depth, node_limit.
    on_game(number, game) is called after each game (the terminal prints it).
    """
    label_a, label_b = player_names(name_a, name_b)
    player_a = EnginePlayer(load_engine(name_a), label_a, **limits)
    player_b = EnginePlayer(load_engine(name_b), label_b, **limits)
    played = []
    for number in range(games):
        white, black = (player_a, player_b) if number % 2 == 0 else (player_b, player_a)
        begin = time.perf_counter()
        record = play_game(white, black, start=start, max_plies=max_plies)
        played.append(MatchGame(white.name, black.name, record, time.perf_counter() - begin))
        if on_game:
            on_game(number + 1, played[-1])
    return played


def score_for(name: str, played: list[MatchGame]) -> tuple[int, int, int]:
    """(wins, draws, losses) of the player called `name`."""
    wins = draws = losses = 0
    for game in played:
        result = game.record.result
        if result == "1/2-1/2":
            draws += 1
        elif (result == "1-0") == (game.white == name):
            wins += 1
        else:
            losses += 1
    return wins, draws, losses


def average_depths(game: MatchGame, start=None) -> tuple[float, float]:
    """Average search depth of White and of Black in one game."""
    white_first = make_board(start).turn
    depths = {True: [], False: []}
    for index, stats in enumerate(game.record.stats):
        is_white = white_first if index % 2 == 0 else not white_first
        depths[is_white].append(stats.get("depth", 0))
    average = lambda values: sum(values) / len(values) if values else 0.0
    return average(depths[True]), average(depths[False])


def save_pgn(played: list[MatchGame], name_a: str, name_b: str,
             folder: Path = RESULTS_DIR) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = folder / f"match_{name_a}_vs_{name_b}_{stamp}.pgn"
    path.write_text("\n\n".join(game.record.pgn for game in played) + "\n", encoding="utf-8")
    return path


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Play engine A against engine B.")
    parser.add_argument("engine_a", help="file name in engine/, e.g. alphabeta")
    parser.add_argument("engine_b", help="file name in engine/, e.g. master")
    parser.add_argument("--games", type=int, default=2, help="number of games (default 2)")
    parser.add_argument("--time", type=float, help="seconds per move")
    parser.add_argument("--depth", type=int, help="maximum search depth")
    parser.add_argument("--nodes", type=int, help="node budget per move")
    parser.add_argument("--start", help="start position: a FEN, or SAN moves like 'e4 e5 Nf3'")
    parser.add_argument("--max-plies", type=int, default=300,
                        help="the game is a draw after this many half-moves (default 300)")
    parser.add_argument("--out", type=Path, default=RESULTS_DIR, help="folder for the PGN file")
    args = parser.parse_args(argv)

    limits = {"time_limit": args.time, "depth": args.depth, "node_limit": args.nodes}
    limits = {key: value for key, value in limits.items() if value is not None}
    if not limits:
        limits = {"time_limit": 1.0}      # a safe default: one second per move
    label_a, label_b = player_names(args.engine_a, args.engine_b)
    print(f"{label_a} vs {label_b}, {args.games} games, limits: {limits}")

    def show(number: int, game: MatchGame) -> None:
        record = game.record
        white_depth, black_depth = average_depths(game, args.start)
        print(f"Game {number}: {game.white} (White) vs {game.black} (Black): "
              f"{record.result} by {record.reason}, {len(record.moves)} plies, "
              f"avg depth {white_depth:.1f} / {black_depth:.1f}, {game.seconds:.0f} s")

    played = run_match(args.engine_a, args.engine_b, games=args.games, start=args.start,
                       max_plies=args.max_plies, on_game=show, **limits)

    wins, draws, losses = score_for(label_a, played)
    points = wins + 0.5 * draws
    print(f"\n{label_a}: +{wins} ={draws} -{losses}  "
          f"({points:g}/{len(played)} points against {label_b})")
    print(f"PGN saved to {save_pgn(played, args.engine_a, args.engine_b, args.out)}")


if __name__ == "__main__":
    main()
