"""Level 3 search with the PeSTO evaluation (Experiments 3 and 6; owner: Hưng).

Same search as engine/alphabeta.py (alpha-beta, MVV-LVA ordering, iterative deepening,
no quiescence); only the evaluation changes: engine/evaluation/pesto.py instead of
Simplified. In Experiment 6 this is "Level 3 + PeSTO".
"""
from engine._variant import load_variant
from engine.evaluation.pesto import evaluate

_code = load_variant("alphabeta", evaluate, "alphabeta_pesto")
search = _code.search
search_fixed_depth = _code.search_fixed_depth
