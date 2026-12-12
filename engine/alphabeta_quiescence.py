"""Level 3 + quiescence search, with the Simplified evaluation (Experiment 6; owner: Hưng).

Same code as engine/master.py (Level 4: alpha-beta, MVV-LVA ordering, iterative deepening,
quiescence search), but with Level 3's evaluation (Simplified) instead of PeSTO. So it
differs from Level 3 only by the quiescence search, and from Level 4 only by the evaluation.
Like Level 4, its node budget counts the quiescence nodes.
"""
from engine._variant import load_variant
from engine.evaluation.simplified import evaluate

_code = load_variant("master", evaluate, "alphabeta_quiescence")
search = _code.search
search_fixed_depth = _code.search_fixed_depth
