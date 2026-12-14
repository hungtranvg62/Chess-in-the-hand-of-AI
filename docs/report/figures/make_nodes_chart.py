"""Makes figures/nodes_vs_depth.pdf (Section 8, Experiment 2).

The same chart as benchmark/analyze.py makes from results/exp12_nodes.csv, but without the rows of
the alpha-beta version with a transposition table, which the report does not discuss.
Run from the repository root: python docs/report/figures/make_nodes_chart.py
"""
import shutil
import sys
import tempfile
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))   # the repository root
from benchmark import analyze  # noqa: E402

frame = pd.read_csv("results/exp12_nodes.csv")
frame = frame[frame["algorithm"] != "alphabeta_ordering_tt"]
with tempfile.TemporaryDirectory() as tmp:
    analyze.analyze_nodes(frame, Path(tmp))
    shutil.copy(Path(tmp) / "nodes_vs_depth.pdf", "docs/report/figures/nodes_vs_depth.pdf")
print("wrote docs/report/figures/nodes_vs_depth.pdf")
