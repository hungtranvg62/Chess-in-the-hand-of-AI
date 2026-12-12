"""Level 3 search with the material evaluation (Experiment 3; owner: Hưng).

Same search as engine/alphabeta.py (alpha-beta, MVV-LVA ordering, iterative deepening);
only the evaluation changes: engine/evaluation/material.py instead of Simplified.
"""
from engine._variant import load_variant
from engine.evaluation.material import evaluate

_code = load_variant("alphabeta", evaluate, "alphabeta_material")
search = _code.search
search_fixed_depth = _code.search_fixed_depth
