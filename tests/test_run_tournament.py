"""Checks for benchmark/run_tournament.py and game/openings.py."""
import csv
import io

import chess
import chess.pgn
import pytest

from benchmark import run_tournament as rt
from game.openings import load_openings


def write_openings(tmp_path, text):
    path = tmp_path / "openings.txt"
    path.write_text(text, encoding="utf-8")
    return path


# --- openings ---

def test_openings_skip_comments_and_empty_lines(tmp_path):
    path = write_openings(tmp_path, "# Ruy Lopez\ne4 e5 Nf3 Nc6 Bb5\n\nd4 d5 c4\n")
    assert load_openings(path) == ["e4 e5 Nf3 Nc6 Bb5", "d4 d5 c4"]


def test_illegal_opening_names_its_line(tmp_path):
    path = write_openings(tmp_path, "e4 e5\ne4 e5 Ke3\n")      # Ke3 is not legal
    with pytest.raises(ValueError, match="line 2"):
        load_openings(path)


def test_same_opening_twice_is_refused(tmp_path):
    path = write_openings(tmp_path, "e4 e5\ne4 e5\n")
    with pytest.raises(ValueError, match="twice"):
        load_openings(path)


# --- adjudication ---

def play_adjudicator(fen, plies):
    """Call a fresh adjudicator `plies` times on the same position."""
    judge = rt.Adjudicator()
    board = chess.Board(fen)
    return [judge(board) for _ in range(plies)]


QUEEN_UP = "4k3/8/8/8/8/8/8/3QK3 w - - 0 1"         # White +900
EQUAL = "4k3/4p3/8/8/8/8/4P3/4K3 w - - 0 1"


def test_six_pawns_ahead_for_six_half_moves_wins():
    decisions = play_adjudicator(QUEEN_UP, 6)
    assert decisions[:5] == [None] * 5
    assert decisions[5] == "1-0"


def test_equal_position_at_ply_160_is_a_draw():
    decisions = play_adjudicator(EQUAL, rt.LAST_PLY)
    assert decisions[:-1] == [None] * (rt.LAST_PLY - 1)
    assert decisions[-1] == "1/2-1/2"


def test_finished_game_is_never_adjudicated():
    # White is 25 pawns ahead but is checkmated: the real result (0-1) must stand.
    checkmate = "7k/QQQ5/8/8/8/8/5PPP/4r1K1 w - - 0 1"
    assert play_adjudicator(checkmate, 10) == [None] * 10


# --- schedule, limits and Elo ---

def test_every_pair_plays_every_opening_with_both_colours():
    limits = rt.parse_limits(["greedy", "alphabeta", "master"], [])
    jobs = rt.make_schedule(["greedy", "alphabeta", "master"], ["e4", "d4"], limits)
    assert len(jobs) == 3 * 2 * 2                          # 3 pairs x 2 openings x 2 colours
    pairs = {(job.white, job.black, job.opening) for job in jobs}
    assert ("alphabeta", "master", "e4") in pairs and ("master", "alphabeta", "e4") in pairs
    assert [job.game for job in jobs] == list(range(1, 13))


def test_vs_plays_only_against_one_engine():
    engines = ["alphabeta_quiescence", "alphabeta_pesto", "master", "alphabeta"]
    limits = rt.parse_limits(engines, [])
    jobs = rt.make_schedule(engines, ["e4", "d4"], limits, vs="alphabeta")
    assert len(jobs) == 3 * 2 * 2                          # 3 pairs x 2 openings x 2 colours
    assert all("alphabeta" in (job.white, job.black) for job in jobs)
    assert {job.white for job in jobs} == set(engines)     # both colours for every pair
    assert [job.game for job in jobs] == list(range(1, 13))


def test_limit_option_changes_one_engine():
    limits = rt.parse_limits(["alphabeta", "master"], ["master=nodes:30000"])
    assert limits["master"] == {"node_limit": 30000}
    assert limits["alphabeta"] == rt.DEFAULT_LIMITS["alphabeta"]
    with pytest.raises(SystemExit):
        rt.parse_limits(["alphabeta", "master"], ["master=speed:9"])


def test_elo_difference():
    assert rt.elo_difference(0.5) == 0
    assert rt.elo_difference(0.76) == pytest.approx(200, abs=3)  # plan, Section 11
    assert rt.elo_difference(1.0) == float("inf")


@pytest.mark.parametrize("argv, message", [
    (["alphabeta", "alphabeta", "master"], "each one only once"),
    (["alphabeta", "no_such_engine"], "cannot use engine"),
    (["alphabeta", "tt"], "cannot use engine"),              # tt.py has no search()
    (["alphabeta", "master", "--openings", "missing.txt"], "opening file not found"),
])
def test_clear_error_messages(argv, message):
    with pytest.raises(SystemExit, match=message):
        rt.main(argv)


# --- a small real tournament ---

def test_tiny_tournament_saves_csv_and_pgn(tmp_path, capsys):
    openings = write_openings(tmp_path, "e4 e5\nd4 d5 c4\n")
    rt.main(["random_player", "alphabeta", "--openings", str(openings),
             "--limit", "alphabeta=depth:1", "--workers", "1", "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert "4 games" in out and "random_player vs alphabeta" in out

    rows = list(csv.DictReader(next(tmp_path.glob("tournament_*.csv")).open(encoding="utf-8")))
    assert len(rows) == 4
    assert {row["result"] for row in rows} <= {"1-0", "0-1", "1/2-1/2"}
    assert int(rows[0]["plies"]) <= rt.LAST_PLY

    text = io.StringIO(next(tmp_path.glob("tournament_*.pgn")).read_text(encoding="utf-8"))
    games = [chess.pgn.read_game(text) for _ in range(4)]
    assert all(game is not None for game in games)
    assert games[0].headers["Event"].startswith("Tournament game")


def test_parallel_workers_give_the_same_games(tmp_path):
    openings = ["e4 e5", "d4 d5 c4"]
    limits = rt.parse_limits(["random_player", "alphabeta"], ["alphabeta=depth:1"])
    jobs = rt.make_schedule(["random_player", "alphabeta"], openings, limits)
    one = rt.run(jobs, 1, tmp_path / "a.csv", tmp_path / "a.pgn")
    two = rt.run(jobs, 2, tmp_path / "b.csv", tmp_path / "b.pgn")
    def without_times(rows):
        return [{k: v for k, v in r.items() if "time" not in k and k != "seconds"} for r in rows]
    assert without_times(one) == without_times(two)       # seeded: replayable in any process
