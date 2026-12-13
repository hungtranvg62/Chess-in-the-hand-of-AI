"""Tables and charts for the report and slides (owner: Hưng).

Plan, Section 12 ("Expected charts"). Reads the CSV files in results/ and writes tables
(CSV + LaTeX) and charts (PNG + PDF) into results/analysis/<name of the CSV file>/.

The kind of each CSV file is found from its columns (formats on the task page):
- tournament (Experiments 3, 4, 6), written by run_tournament.py:
    game, opening_id, opening, white, black, result, reason, plies, white_depth, ...
- nodes (Experiments 1, 2), written by run_nodes.py:
    position_id, fen, algorithm, depth, score, move, nodes, time
- puzzles (Experiments 5 and 6), written by run_puzzles.py:
    puzzle_id, engine, node_limit, best_moves, move_played, solved, depth, nodes, time

Usage:
    python -m benchmark.analyze                          # every CSV file in results/
    python -m benchmark.analyze results/tournament_x.csv # one file
"""
from __future__ import annotations

import argparse
import math
import numbers
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")                      # draw to files only, no window
import matplotlib.pyplot as plt            # noqa: E402
import pandas as pd                        # noqa: E402
from matplotlib import transforms          # noqa: E402
from matplotlib.ticker import FuncFormatter, NullFormatter  # noqa: E402

from benchmark.run_tournament import elo_difference, elo_with_interval, points  # noqa: E402

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"

# Names shown in tables and charts. Engines not listed keep their file name.
LEVEL_NAMES = {
    "random_player": "Random",
    "greedy": "Level 1 (greedy)",
    "minimax": "Level 2 (minimax)",
    "alphabeta_material": "Level 3 + material",      # Experiment 3: Level 3 search,
    "alphabeta": "Level 3 (alpha-beta)",              # material / Simplified / PeSTO
    "alphabeta_pesto": "Level 3 + PeSTO",             # Experiments 3 and 6
    "alphabeta_quiescence": "Level 3 + quiescence",   # Experiment 6
    "master": "Level 4 (master)",
}
LEVEL_ORDER = list(LEVEL_NAMES)

# Search algorithms in run_nodes.py (Experiments 1, 2), from the baseline to the best.
# "alphabeta" here is plain alpha-beta WITHOUT move ordering, so it is not Level 3.
ALGORITHM_NAMES = {
    "minimax": "Minimax",
    "alphabeta": "Alpha-beta (no ordering)",
    "alphabeta_ordering": "Alpha-beta + ordering",
    "alphabeta_ordering_tt": "Alpha-beta + ordering + TT",
}
ALGORITHM_ORDER = list(ALGORITHM_NAMES)

# Chart style (dataviz reference palette, first 4 slots, fixed order, never cycled).
# Checked with the skill's scripts/validate_palette.js, light mode, adjacent pairs (the
# rule for line charts): all checks pass, worst colour-blind pair dE 11.8 (target 8).
# Orange, aqua and yellow have less than 3:1 contrast on white, so every chart with
# them also has direct labels or a table. Line style and marker are a second
# encoding, so the lines can be told apart without colour (grey print).
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]   # blue, orange, aqua, yellow
LINE_STYLES = ["-", "--", ":", "-."]
MARKERS = ["o", "s", "^", "D"]
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
LABEL_SIZE = 9                                # points, for labels inside charts

KINDS = {
    "tournament": {"white", "black", "result", "white_depth", "black_depth"},
    "nodes": {"position_id", "algorithm", "depth", "score", "nodes", "time"},
    "puzzles": {"puzzle_id", "engine", "solved"},
}


# --- small helpers ---

def display(name: str) -> str:
    return LEVEL_NAMES.get(name, name)


def level_sort(names) -> list[str]:
    """Levels first (Random, 1, 2, 3, 4), then any other engine by name."""
    return sorted(names, key=lambda n: (LEVEL_ORDER.index(n) if n in LEVEL_ORDER
                                        else len(LEVEL_ORDER), n))


def algorithm_name(name: str) -> str:
    return ALGORITHM_NAMES.get(name, display(name))


def algorithm_sort(names) -> list[str]:
    """Known algorithms first (minimax ... + TT), then others in the order given."""
    names = list(dict.fromkeys(names))
    return sorted(names, key=lambda n: (ALGORITHM_ORDER.index(n) if n in ALGORITHM_ORDER
                                        else len(ALGORITHM_ORDER) + names.index(n)))


def spread_labels(targets, gap: float) -> list[float]:
    """Positions for labels near the heights in targets, at least gap apart.

    Labels that would overlap are joined into one group, spaced by gap and centred on
    the mean of their targets, so each label stays as close to its own line as it can.
    """
    order = sorted(range(len(targets)), key=lambda i: targets[i])
    groups: list[list[int]] = []

    def bottom(group):
        return sum(targets[i] for i in group) / len(group) - (len(group) - 1) * gap / 2

    for i in order:
        groups.append([i])
        while len(groups) > 1 and bottom(groups[-1]) - (bottom(groups[-2]) +
                                                        (len(groups[-2]) - 1) * gap) < gap:
            groups[-2:] = [groups[-2] + groups[-1]]
    positions = [0.0] * len(targets)
    for group in groups:
        for k, i in enumerate(group):
            positions[i] = bottom(group) + k * gap
    return positions


def kind_of(frame: pd.DataFrame) -> str | None:
    columns = set(frame.columns)
    for kind, needed in KINDS.items():
        if needed <= columns:
            return kind
    return None


def effective_branching_factor(nodes: float, depth: int) -> float:
    """Effective branching factor b* (plan, Section 12; AIMA, Section 3.6.1).

    Formula: N + 1 = 1 + b* + b*^2 + ... + b*^depth, where N does NOT count the root
    (the "1" on the right is the root). Our engines count the root too (alphabeta.py,
    run_nodes.py), so N = nodes - 1. Check: at depth 1, b* is then exactly the number
    of legal moves (start position: 21 nodes counted, 20 legal moves, b* = 20).
    """
    generated = nodes - 1                   # N: the nodes below the root
    if depth <= 0 or generated <= 0:
        return float("nan")
    target = generated + 1

    def total(b):
        return sum(b ** i for i in range(depth + 1))

    low, high = 0.0, max(2.0, nodes)
    for _ in range(200):                    # bisection: total(b) grows with b
        middle = (low + high) / 2
        if total(middle) < target:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def wilson_interval(successes: int, total: int) -> tuple[float, float]:
    """95% confidence interval for a proportion (Wilson score interval)."""
    if total == 0:
        return float("nan"), float("nan")
    z = 1.96
    p = successes / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    margin = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return max(0.0, centre - margin), min(1.0, centre + margin)


def as_bool(value) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def geometric_mean(values) -> float:
    values = [v for v in values if v > 0]
    return math.exp(sum(math.log(v) for v in values) / len(values)) if values else float("nan")


def latex_escape(text: str) -> str:
    for char, escaped in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"),
                          ("#", r"\#"), ("_", r"\_"), ("$", r"\$")):
        text = text.replace(char, escaped)
    return text


def save_table(frame: pd.DataFrame, folder: Path, name: str, caption: str) -> None:
    """Save a table as CSV (for checking) and as LaTeX (for the report).

    The LaTeX needs the booktabs and adjustbox packages. A table wider than the page
    is shrunk to fit (adjustbox "max width"); a narrow one keeps its size.
    """
    frame.to_csv(folder / f"{name}.csv", index=False)
    # Text columns left, numbers right. (Not "dtype == object": in pandas 3 text
    # columns have the "str" dtype, so that test made every column right-aligned.)
    columns = " ".join("r" if pd.api.types.is_numeric_dtype(frame[c]) else "l"
                       for c in frame.columns)
    # The label names the experiment folder too (tab:exp4_levels:pairs), so tables of
    # different experiments can sit in one report without clashing.
    lines = [r"\begin{table}[ht]", r"\centering", f"\\caption{{{latex_escape(caption)}}}",
             f"\\label{{tab:{folder.name}:{name}}}", r"\begin{adjustbox}{max width=\linewidth}",
             f"\\begin{{tabular}}{{{columns}}}", r"\toprule",
             " & ".join(latex_escape(str(c)) for c in frame.columns) + r" \\", r"\midrule"]
    for row in frame.itertuples(index=False):
        lines.append(" & ".join(latex_cell(v) for v in row) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{adjustbox}", r"\end{table}", ""]
    (folder / f"{name}.tex").write_text("\n".join(lines), encoding="utf-8")


def latex_cell(value) -> str:
    """One table cell for LaTeX: a real minus sign and a real infinity sign."""
    if isinstance(value, float) and math.isinf(value):
        return r"$+\infty$" if value > 0 else r"$-\infty$"
    text = latex_escape(format_cell(value))
    # numbers.Real also covers numpy's int64, which is not a Python int.
    if isinstance(value, numbers.Real) and text.startswith("-") and len(text) > 1:
        return "$-$" + text[1:]
    return text


def format_cell(value) -> str:
    if isinstance(value, float):
        if math.isinf(value):
            return "+inf" if value > 0 else "-inf"
        if math.isnan(value):
            return "-"
        return f"{value:.2f}" if abs(value) < 100 else f"{value:.0f}"
    return str(value)


def new_chart(width=6.4, height=3.6):
    figure, axes = plt.subplots(figsize=(width, height))
    axes.spines[["top", "right"]].set_visible(False)
    axes.spines[["left", "bottom"]].set_color(MUTED)
    axes.tick_params(colors=MUTED, labelcolor=INK, labelsize=10)
    axes.grid(color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)
    return figure, axes


def label_line_ends(figure, axes, ends) -> None:
    """Write each line's name just right of its last point, without two names overlapping.

    ends: (name, x, y) in data units. Heights are compared as fractions of the axes
    height (this also works on a log scale), and pushed apart by spread_labels.
    """
    figure.tight_layout()                      # final axes size, so the gap is right
    axes.autoscale_view()
    to_axes = axes.transScale + axes.transLimits            # data -> 0..1 of the axes
    heights = [to_axes.transform((x, y))[1] for _, x, y in ends]
    axes_points = axes.get_position().height * figure.get_figheight() * 72
    places = spread_labels(heights, gap=1.3 * LABEL_SIZE / axes_points)
    x_data_y_axes = transforms.blended_transform_factory(axes.transData, axes.transAxes)
    shifted = transforms.offset_copy(x_data_y_axes, fig=figure, x=8, units="points")
    for (name, x, _), place in zip(ends, places):
        axes.text(x, place, name, transform=shifted, va="center", color=INK,
                  fontsize=LABEL_SIZE)


def save_chart(figure, folder: Path, name: str) -> None:
    figure.tight_layout()
    figure.savefig(folder / f"{name}.png", dpi=200)
    figure.savefig(folder / f"{name}.pdf")       # vector version for LaTeX
    plt.close(figure)


# --- tournaments: Experiments 3, 4, 6 ---

def tournament_tables(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = frame.to_dict("records")
    engines = level_sort(set(frame["white"]) | set(frame["black"]))

    pairs = []
    for i, first in enumerate(engines):
        for second in engines[i + 1:]:
            results = [points(r, first) for r in rows if {r["white"], r["black"]} == {first, second}]
            if not results:
                continue
            elo, low, high = elo_with_interval(results)
            pairs.append({"Engine A": display(first), "Engine B": display(second),
                          "Games": len(results), "A wins": results.count(1.0),
                          "Draws": results.count(0.5), "A losses": results.count(0.0),
                          "A score %": round(100 * sum(results) / len(results), 1),
                          "Elo A-B": elo, "CI low": low, "CI high": high})

    summary = []
    for engine in engines:
        own = [r for r in rows if engine in (r["white"], r["black"])]
        results = [points(r, engine) for r in own]
        side = ["white" if r["white"] == engine else "black" for r in own]
        elo, low, high = elo_with_interval(results)
        summary.append({
            "Engine": display(engine), "Games": len(results), "Points": sum(results),
            "Score %": round(100 * sum(results) / len(results), 1),
            "Elo vs rest": elo, "CI low": low, "CI high": high,
            # Median, not mean: one game can have a huge depth (a forced draw lets iterative
            # deepening run until the node budget ends; game 489 of Experiment 4: 1,503).
            "Median depth": round(statistics.median(r[f"{s}_depth"] for r, s in zip(own, side)), 2),
            "Avg nodes/move": round(sum(r[f"{s}_nodes"] for r, s in zip(own, side)) / len(own)),
            "Avg s/move": round(sum(r[f"{s}_time"] for r, s in zip(own, side)) / len(own), 2)})
    return pd.DataFrame(pairs), pd.DataFrame(summary)


def chart_elo(summary: pd.DataFrame, folder: Path) -> None:
    """Elo of each engine against the rest of the field, with its 95% CI."""
    figure, axes = new_chart(height=0.6 * len(summary) + 1.4)
    names = list(summary["Engine"])
    finite = [v for v in summary[["Elo vs rest", "CI low", "CI high"]].to_numpy().ravel()
              if math.isfinite(v)]
    edge = max([abs(v) for v in finite] + [400]) * 1.15   # where infinite values are drawn
    for y, row in enumerate(summary.itertuples(index=False)):
        elo, low, high = row[4], row[5], row[6]
        if math.isfinite(elo):
            low = low if math.isfinite(low) else -edge
            high = high if math.isfinite(high) else edge
            axes.plot([low, high], [y, y], color=SERIES[0], linewidth=2, solid_capstyle="round")
            axes.plot(elo, y, "o", color=SERIES[0], markersize=8,
                      markeredgecolor="white", markeredgewidth=2)
            axes.annotate(f"{elo:+.0f}", (elo, y), xytext=(0, 9), textcoords="offset points",
                          ha="center", color=INK, fontsize=9)
        else:                                # 0% or 100% score: the Elo formula has no value
            x = edge if elo > 0 else -edge
            axes.plot(x, y, ">" if elo > 0 else "<", color=SERIES[0], markersize=9)
            axes.annotate("won every game" if elo > 0 else "lost every game", (x, y),
                          xytext=(-8 if elo > 0 else 8, 9), textcoords="offset points",
                          ha="right" if elo > 0 else "left", color=MUTED, fontsize=9)
    axes.axvline(0, color=MUTED, linewidth=1)
    axes.set_yticks(range(len(names)), names)
    axes.set_ylim(-0.6, len(names) - 0.4)
    axes.set_xlim(-edge * 1.05, edge * 1.05)
    axes.set_xlabel("Elo difference against the other engines (95% CI)", color=INK)
    axes.grid(axis="y", visible=False)
    save_chart(figure, folder, "elo")


def chart_bars(labels, values, folder: Path, name: str, xlabel: str,
               errors=None, value_format="{:.2f}", limit=None) -> None:
    """Horizontal bars, one colour (one series), the value printed at the end of each bar."""
    figure, axes = new_chart(height=0.6 * len(labels) + 1.4)
    positions = range(len(labels))
    axes.barh(positions, values, height=0.55, color=SERIES[0], xerr=errors,
              error_kw={"ecolor": MUTED, "elinewidth": 1.2, "capsize": 3})
    for y, value in zip(positions, values):
        axes.annotate(value_format.format(value), (value, y), xytext=(6, -10 if errors else 0),
                      textcoords="offset points", va="center", color=INK, fontsize=9)
    axes.set_yticks(list(positions), labels)
    axes.invert_yaxis()                      # first level on top
    axes.set_xlabel(xlabel, color=INK)
    axes.grid(axis="y", visible=False)
    right = limit if limit is not None else max(values) * 1.18 if len(values) else 1
    axes.set_xlim(0, right)
    save_chart(figure, folder, name)


def analyze_tournament(frame: pd.DataFrame, folder: Path) -> list[str]:
    pairs, summary = tournament_tables(frame)
    save_table(pairs, folder, "pairs", "Results of each pair of engines (score from Engine A's side)")
    save_table(summary, folder, "engines", "Score, Elo against the other engines, and search depth per engine")
    chart_elo(summary, folder)
    chart_bars(list(summary["Engine"]), list(summary["Median depth"]), folder, "depth",
               "Median search depth per move (half-moves)")
    lines = [f"{len(frame)} games"]
    lines += [f"{r['Engine A']} vs {r['Engine B']}: +{r['A wins']} ={r['Draws']} -{r['A losses']} "
              f"({r['A score %']}%)" for r in pairs.to_dict("records")]
    return lines


# --- nodes: Experiments 1, 2 ---

def analyze_nodes(frame: pd.DataFrame, folder: Path) -> list[str]:
    algorithms = algorithm_sort(frame["algorithm"])            # minimax first, then better ones
    if len(algorithms) > len(SERIES):
        raise ValueError(f"{len(algorithms)} algorithms, but a chart can show at most "
                         f"{len(SERIES)}: split the CSV file")

    # Experiment 1: at the same position and depth, every algorithm must give the same score.
    checks = []
    for depth, group in frame.groupby("depth"):
        same = group.groupby("position_id")["score"].nunique() == 1
        checks.append({"Depth": int(depth), "Positions": int(same.size),
                       "Same score": int(same.sum()),
                       "Same score %": round(100 * same.mean(), 1)})
    exp1 = pd.DataFrame(checks)
    save_table(exp1, folder, "exp1_same_score",
               "Experiment 1: positions where all algorithms give the same score")

    # Experiment 2: nodes, time and effective branching factor per algorithm and depth.
    frame = frame.assign(bstar=[effective_branching_factor(n, d)
                                for n, d in zip(frame["nodes"], frame["depth"])])
    rows = []
    for algorithm in algorithms:
        part = frame[frame["algorithm"] == algorithm]
        for depth, group in part.groupby("depth"):
            rows.append({"Algorithm": algorithm_name(algorithm), "Depth": int(depth),
                         "Positions": len(group),
                         "Nodes (geo. mean)": round(geometric_mean(group["nodes"])),
                         "Time s (mean)": round(group["time"].mean(), 3),
                         "b* (mean)": round(group["bstar"].mean(), 2)})
    exp2 = pd.DataFrame(rows)
    save_table(exp2, folder, "exp2_nodes",
               "Experiment 2: nodes searched, time and effective branching factor b*")

    # Chart 1: nodes vs depth, log scale, one line per algorithm, named at its end.
    figure, axes = new_chart(width=7.2)
    ends = []                                  # (name, last depth, nodes there)
    for slot, algorithm in enumerate(algorithms):
        name = algorithm_name(algorithm)
        part = exp2[exp2["Algorithm"] == name]
        axes.plot(part["Depth"], part["Nodes (geo. mean)"], color=SERIES[slot],
                  linestyle=LINE_STYLES[slot], marker=MARKERS[slot], linewidth=2,
                  markersize=7, markeredgecolor="white", label=name)
        ends.append((name, part["Depth"].iloc[-1], part["Nodes (geo. mean)"].iloc[-1]))
    axes.set_yscale("log")
    axes.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))   # 10,000 not 10^4
    axes.yaxis.set_minor_formatter(NullFormatter())
    axes.set_xticks(sorted(frame["depth"].unique()))
    axes.set_xlabel("Search depth (half-moves)", color=INK)
    axes.set_ylabel("Nodes searched (geometric mean)", color=INK)
    axes.set_xlim(right=frame["depth"].max() + 0.8)            # room for the end labels
    axes.legend(frameon=False, fontsize=LABEL_SIZE, labelcolor=INK)
    label_line_ends(figure, axes, ends)
    save_chart(figure, folder, "nodes_vs_depth")

    # Chart 2: effective branching factor at the deepest depth every algorithm reached.
    deepest = int(exp2.groupby("Algorithm")["Depth"].max().min())
    at_depth = exp2[exp2["Depth"] == deepest]
    chart_bars(list(at_depth["Algorithm"]), list(at_depth["b* (mean)"]), folder, "branching_factor",
               f"Effective branching factor b* at depth {deepest} (smaller is better)")

    total = int(exp1["Positions"].sum())
    same = int(exp1["Same score"].sum())
    return [f"Experiment 1: same score in {same}/{total} position-depth checks",
            f"Experiment 2: {len(algorithms)} algorithms, depths "
            f"{sorted(int(d) for d in frame['depth'].unique())}"]


# --- puzzles: Experiments 5 and 6 ---

def analyze_puzzles(frame: pd.DataFrame, folder: Path) -> list[str]:
    frame = frame.assign(solved=frame["solved"].map(as_bool))
    rows = []
    for engine in level_sort(frame["engine"].unique()):
        group = frame[frame["engine"] == engine]
        solved, total = int(group["solved"].sum()), len(group)
        low, high = wilson_interval(solved, total)
        row = {"Engine": display(engine), "Puzzles": total, "Solved": solved,
               "Solved %": round(100 * solved / total, 1),
               "CI low %": round(100 * low, 1), "CI high %": round(100 * high, 1)}
        for column, title in (("node_limit", "Node limit"), ("depth", "Median depth"),
                              ("nodes", "Avg nodes"), ("time", "Avg s")):
            if column in group:          # depth: median, like the tournament table
                value = group[column].median() if column == "depth" else group[column].mean()
                row[title] = round(float(value), 2)
        rows.append(row)
    table = pd.DataFrame(rows)
    # No experiment number in the caption: Experiments 5 and 6 both use this table.
    save_table(table, folder, "puzzles", "WAC puzzles solved per engine (95% CI)")
    percent = list(table["Solved %"])
    errors = [[p - lo for p, lo in zip(percent, table["CI low %"])],
              [hi - p for p, hi in zip(percent, table["CI high %"])]]
    chart_bars(list(table["Engine"]), percent, folder, "solve_rate",
               "WAC puzzles solved (%, 95% CI)", errors=errors, value_format="{:.0f}%", limit=105)
    return [f"{r['Engine']}: {r['Solved']}/{r['Puzzles']} ({r['Solved %']}%)"
            for r in table.to_dict("records")]


ANALYZERS = {"tournament": analyze_tournament, "nodes": analyze_nodes, "puzzles": analyze_puzzles}


def analyze_file(path: Path, out_root: Path) -> tuple[str | None, list[str]]:
    frame = pd.read_csv(path)
    kind = kind_of(frame)
    if kind is None or frame.empty:
        return None, []
    folder = out_root / path.stem
    folder.mkdir(parents=True, exist_ok=True)
    return kind, ANALYZERS[kind](frame, folder)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Make tables and charts from results/*.csv")
    parser.add_argument("files", nargs="*", type=Path, help="CSV files (default: all in results/)")
    parser.add_argument("--results", type=Path, default=RESULTS_DIR, help="folder with CSV files")
    parser.add_argument("--out", type=Path, help="output folder (default: <results>/analysis)")
    args = parser.parse_args(argv)

    files = args.files or sorted(args.results.glob("*.csv"))
    out_root = args.out or args.results / "analysis"
    if not files:
        raise SystemExit(f"no CSV files found in {args.results}")
    for path in files:
        kind, lines = analyze_file(path, out_root)
        if kind is None:
            print(f"skipped {path.name}: unknown columns or no rows")
            continue
        print(f"{path.name} ({kind}) -> {out_root / path.stem}")
        for line in lines:
            print(f"  {line}")


if __name__ == "__main__":
    main()
