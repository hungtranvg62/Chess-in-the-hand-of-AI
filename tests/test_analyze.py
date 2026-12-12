"""Checks for benchmark/analyze.py (tables and charts for the report).

The CSV files here are tiny hand-made examples in the agreed formats, not real results.
"""
import math

import pandas as pd
import pytest

from benchmark import analyze as an


def write_csv(folder, name, rows):
    path = folder / name
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


TOURNAMENT = [  # alphabeta vs master: master wins 2, 1 draw
    {"game": 1, "opening_id": 1, "opening": "e4 e5", "white": "alphabeta", "black": "master",
     "result": "0-1", "reason": "checkmate", "plies": 40, "white_depth": 4.0, "black_depth": 3.8,
     "white_nodes": 20000, "black_nodes": 35000, "white_time": 2.0, "black_time": 2.5, "seconds": 90},
    {"game": 2, "opening_id": 1, "opening": "e4 e5", "white": "master", "black": "alphabeta",
     "result": "1-0", "reason": "adjudicated", "plies": 30, "white_depth": 4.0, "black_depth": 4.2,
     "white_nodes": 36000, "black_nodes": 21000, "white_time": 2.6, "black_time": 2.1, "seconds": 70},
    {"game": 3, "opening_id": 2, "opening": "d4 d5", "white": "alphabeta", "black": "master",
     "result": "1/2-1/2", "reason": "threefold_repetition", "plies": 60, "white_depth": 4.4,
     "black_depth": 4.0, "white_nodes": 22000, "black_nodes": 34000, "white_time": 2.2,
     "black_time": 2.4, "seconds": 120},
]

NODES = [  # 2 positions x 2 depths x 2 algorithms; position 2 at depth 2 disagrees
    {"position_id": p, "fen": "x", "algorithm": a, "depth": d,
     "score": 50 if not (p == 2 and d == 2 and a == "alphabeta") else 60,
     "move": "e2e4", "nodes": n, "time": n / 10000}
    for p in (1, 2) for d in (1, 2)
    for a, n in (("minimax", 20 * 20 ** (d - 1) + 20), ("alphabeta", 20 + 2 * 20 ** (d - 1)))
]

PUZZLES = [
    {"puzzle_id": f"WAC.{i:03d}", "engine": engine, "node_limit": 26000, "best_moves": "Qg6",
     "move_played": "Qg6" if ok else "Qh5", "solved": ok, "depth": 4, "nodes": 26000, "time": 2.0}
    for i in range(1, 11)
    for engine, ok in (("alphabeta", i <= 6), ("master", i <= 9))
]


def test_effective_branching_factor():
    # Our engines count the root too. A full tree with 2 moves per position, depth 3:
    # 1 + 2 + 4 + 8 = 15 nodes counted, so b* = 2 (plan, Section 12; AIMA 3.6.1).
    assert an.effective_branching_factor(15, 3) == pytest.approx(2, abs=1e-6)
    assert math.isnan(an.effective_branching_factor(10, 0))
    assert math.isnan(an.effective_branching_factor(1, 2))     # only the root: no tree


def test_branching_factor_at_depth_1_is_the_number_of_legal_moves():
    # Start position, depth 1: 20 legal moves, and every engine counts 21 nodes
    # (the root + 20), as in Harry's nodes.csv. Before the fix b* was 21.
    assert an.effective_branching_factor(21, 1) == pytest.approx(20, abs=1e-6)


def test_wilson_interval_contains_the_rate():
    low, high = an.wilson_interval(6, 10)
    assert low < 0.6 < high
    assert an.wilson_interval(10, 10)[1] == pytest.approx(1.0)


def test_kind_is_found_from_the_columns():
    assert an.kind_of(pd.DataFrame(TOURNAMENT)) == "tournament"
    assert an.kind_of(pd.DataFrame(NODES)) == "nodes"
    assert an.kind_of(pd.DataFrame(PUZZLES)) == "puzzles"
    assert an.kind_of(pd.DataFrame([{"a": 1}])) is None


def test_tournament_tables():
    pairs, engines = an.tournament_tables(pd.DataFrame(TOURNAMENT))
    pair = pairs.iloc[0]
    assert (pair["Engine A"], pair["A wins"], pair["Draws"], pair["A losses"]) == \
        ("Level 3 (alpha-beta)", 0, 1, 2)
    assert pair["Elo A-B"] < 0                          # Level 3 scored 1/6
    master = engines[engines["Engine"] == "Level 4 (master)"].iloc[0]
    assert master["Points"] == 2.5 and master["Score %"] == pytest.approx(83.3)
    assert master["Median depth"] == pytest.approx(4.0)  # median of 3.8, 4.0, 4.0


def test_main_writes_tables_and_charts_for_every_kind(tmp_path, capsys):
    write_csv(tmp_path, "tournament_test.csv", TOURNAMENT)
    write_csv(tmp_path, "nodes_test.csv", NODES)
    write_csv(tmp_path, "puzzles_test.csv", PUZZLES)
    write_csv(tmp_path, "notes.csv", [{"a": 1}])         # unknown format: skipped
    an.main(["--results", str(tmp_path)])
    out = capsys.readouterr().out
    assert "skipped notes.csv" in out
    assert "same score in 3/4" in out    # 2 positions x 2 depths; one disagrees
    assert "Level 4 (master): 9/10 (90.0%)" in out

    analysis = tmp_path / "analysis"
    for folder, files in {
        "tournament_test": ["pairs.tex", "engines.csv", "elo.png", "depth.pdf"],
        "nodes_test": ["exp1_same_score.tex", "exp2_nodes.csv", "nodes_vs_depth.png",
                       "branching_factor.png"],
        "puzzles_test": ["puzzles.tex", "solve_rate.png"],
    }.items():
        for name in files:
            assert (analysis / folder / name).stat().st_size > 0, f"{folder}/{name}"


def test_algorithms_in_fixed_order_with_readable_names():
    # Harry's nodes.csv lists "alphabeta" before "minimax"; the baseline must still come first.
    names = ["alphabeta", "alphabeta_ordering_tt", "minimax", "my_new_search", "alphabeta_ordering"]
    assert an.algorithm_sort(names) == ["minimax", "alphabeta", "alphabeta_ordering",
                                        "alphabeta_ordering_tt", "my_new_search"]
    assert an.algorithm_name("alphabeta") == "Alpha-beta (no ordering)"   # not "Level 3"
    assert an.algorithm_name("my_new_search") == "my_new_search"


def test_spread_labels_keeps_a_gap_and_stays_near_the_lines():
    assert an.spread_labels([0.1, 0.5, 0.9], gap=0.05) == [0.1, 0.5, 0.9]   # far apart: no move
    places = an.spread_labels([0.31, 0.30, 0.8], gap=0.06)                 # first two too close
    assert places[0] - places[1] == pytest.approx(0.06)                    # order kept
    assert (places[0] + places[1]) / 2 == pytest.approx(0.305)             # centred on the lines
    assert places[2] == pytest.approx(0.8)
    chain = an.spread_labels([0.50, 0.52, 0.54], gap=0.05)                 # three in one group
    assert chain == pytest.approx([0.47, 0.52, 0.57])


def test_four_algorithms_get_four_different_styles(tmp_path, monkeypatch):
    # The 4 algorithms of run_nodes.py: before, the 4th line reused the 1st colour.
    rows = [{"position_id": p, "fen": "x", "algorithm": a, "depth": d, "score": 10,
             "move": "e2e4", "nodes": n * d, "time": 0.01}
            for p in (1, 2) for d in (1, 2)
            for a, n in (("alphabeta", 50), ("alphabeta_ordering", 30),
                         ("alphabeta_ordering_tt", 28), ("minimax", 400))]
    drawn = []
    real_plot = an.plt.Axes.plot

    def spy(axes, *args, **kwargs):
        drawn.append((kwargs["label"], kwargs["color"], kwargs["linestyle"], kwargs["marker"]))
        return real_plot(axes, *args, **kwargs)

    monkeypatch.setattr(an.plt.Axes, "plot", spy)
    an.analyze_nodes(pd.DataFrame(rows), tmp_path)
    lines = [d for d in drawn if d[0] in an.ALGORITHM_NAMES.values()]
    assert [d[0] for d in lines] == list(an.ALGORITHM_NAMES.values())     # minimax first
    for i in (1, 2, 3):
        assert len({d[i] for d in lines}) == 4                            # colour, style, marker
    table = pd.read_csv(tmp_path / "exp2_nodes.csv")
    assert table["Algorithm"].iloc[0] == "Minimax"


def test_too_many_algorithms_for_one_chart(tmp_path):
    rows = [{"position_id": 1, "fen": "x", "algorithm": f"a{i}", "depth": 1, "score": 0,
             "move": "e2e4", "nodes": 20, "time": 0.01} for i in range(5)]
    with pytest.raises(ValueError, match="at most 4"):
        an.analyze_nodes(pd.DataFrame(rows), tmp_path)


def test_latex_table_is_escaped(tmp_path):
    an.save_table(pd.DataFrame([{"Engine": "Level 3", "Score %": 50.0}]), tmp_path, "t", "a_b & c")
    text = (tmp_path / "t.tex").read_text(encoding="utf-8")
    assert r"Score \%" in text and r"a\_b \& c" in text and r"\toprule" in text


def test_latex_table_aligns_text_left_and_shrinks_to_page(tmp_path):
    frame = pd.DataFrame([{"Engine": "Level 3", "Elo": -35.5, "Games": 8}])
    an.save_table(frame, tmp_path, "t", "caption")
    text = (tmp_path / "t.tex").read_text(encoding="utf-8")
    assert r"\begin{tabular}{l r r}" in text            # text left, numbers right
    assert r"\begin{adjustbox}{max width=\linewidth}" in text


def test_latex_cells_use_real_minus_and_infinity_signs():
    import numpy as np
    assert an.latex_cell(float("inf")) == r"$+\infty$"
    assert an.latex_cell(float("-inf")) == r"$-\infty$"
    assert an.latex_cell(-35.5) == "$-$35.50"
    assert an.latex_cell(np.int64(-3)) == "$-$3"
    assert an.latex_cell("Level 3 (alpha-beta)") == "Level 3 (alpha-beta)"   # text: hyphen kept
    assert an.latex_cell(float("nan")) == "-"
