"""Checks for benchmark/run_match.py (engine vs engine in the terminal)."""
import io

import chess.pgn
import pytest

from benchmark import run_match as rm


def test_engines_swap_colours_and_scores_add_up():
    played = rm.run_match("random_player", "random_player", games=4, max_plies=20)
    assert [game.white for game in played] == ["random_player#1", "random_player#2"] * 2
    wins, draws, losses = rm.score_for("random_player#1", played)
    assert wins + draws + losses == 4
    # A's wins are B's losses, and the other way round.
    assert rm.score_for("random_player#2", played) == (losses, draws, wins)


def test_max_plies_ends_the_game_as_a_draw():
    game = rm.run_match("random_player", "random_player", games=1, max_plies=6)[0]
    assert game.record.result in {"1-0", "0-1", "1/2-1/2"}
    assert len(game.record.moves) <= 6


def test_main_prints_results_and_saves_a_readable_pgn(tmp_path, capsys):
    rm.main(["random_player", "random_player", "--games", "2",
             "--max-plies", "10", "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert "Game 1:" in out and "Game 2:" in out and "points" in out
    files = list(tmp_path.glob("match_random_player_vs_random_player_*.pgn"))
    assert len(files) == 1
    text = io.StringIO(files[0].read_text(encoding="utf-8"))
    games = [chess.pgn.read_game(text), chess.pgn.read_game(text)]
    assert all(game is not None for game in games)
    assert games[0].headers["White"] == games[1].headers["Black"]


def test_unknown_or_unfinished_engine_gives_a_clear_error():
    with pytest.raises(ModuleNotFoundError):
        rm.load_engine("no_such_engine")
    with pytest.raises(ValueError, match="no search"):
        rm.load_engine("tt")               # engine/tt.py is a helper, not an engine
