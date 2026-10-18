"""final_experiment - Bausteine des finalen Paper-Experiments.

Spezifikation: experiments/final_experiment/README.md (verbindlich).
Einstiegspunkt: experiments/final_experiment/run.py.

Beim Import werden die flachen Modulpfade des Repos (src/sa, src/sat, src/qa,
src/heuristics, src, experiments/solution_verifier) auf sys.path gesetzt, wie in
allen anderen Experimenten. Dadurch funktionieren die Module auch in
Worker-Prozessen (multiprocessing, spawn).
"""
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent.parent
for _p in (_ROOT / "src" / "sa", _ROOT / "src" / "sat", _ROOT / "src" / "qa",
           _ROOT / "src" / "heuristics", _ROOT / "src",
           _ROOT / "experiments" / "solution_verifier"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
