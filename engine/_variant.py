"""Engine versions for the ablation experiments 3 and 6 (owner: Hưng).

A version is the code of an existing engine (alphabeta.py or master.py) with another
evaluation function. Each version loads its OWN copy of that file and changes the copy's
evaluate(), so the real Level 3 and Level 4 are never changed, even when a version and the
real engine run in the same process (as in a tournament game between them).

Both engines read the module-level name `evaluate` at every leaf, and every evaluation
returns centipawns from White's point of view, so swapping it is enough.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType


def load_variant(base: str, evaluate, name: str) -> ModuleType:
    """A fresh copy of engine/<base>.py whose evaluate() is replaced."""
    path = Path(__file__).with_name(f"{base}.py")
    spec = importlib.util.spec_from_file_location(f"engine._{name}_code", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.evaluate = evaluate
    return module
