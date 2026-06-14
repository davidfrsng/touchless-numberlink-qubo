"""instance_audit_edge - encoding-spezifische Haerte (edge) fuer hybrid-vs-qa.

Duenner Wrapper um src/hybrid_reverse_solver/audit_core.py. Die Haerte ist das
SA-SEED-DEFIZIT (wie weit die getunte SA-Startloesung noch vom Ziel weg ist =
Strecke, die Reverse Annealing ueberbruecken muss), NICHT die encoding-
unabhaengige SAT-Effort (die ist fuer cell-vs-edge, src/cell_vs_edge_qa/hardness.py).

Alles 0 QPU. Penalties kommen aus dem neuesten penalty_tuning_edge-Lauf.

Aufruf:
  python run.py [--no-filter] [--seeds=42,0,1] [--emb_timeout=20] [--zephyr_m=6]
                [--A=.. --B=.. --M=..]
Output: results/instance_audit_edge/<timestamp>/ (audit.json/csv/table)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SRC = ROOT / "src"
for p in (SRC / "sa", SRC / "sat", SRC / "heuristics", SRC,
          ROOT / "experiments" / "analyses" / "solution_verifier"):
    sys.path.insert(0, str(p))

from hybrid_reverse_solver.audit_core import run_audit  # noqa: E402

if __name__ == "__main__":
    run_audit("edge")
