"""instance_audit_cell - encoding-spezifische Haerte (cell) pro Instanz.

Duenner Wrapper um src/instance_audit/audit_core.py. Die Haerte ist das
SA-SEED-DEFIZIT (wie weit die getunte SA-Loesung noch vom Grundzustand weg
ist), dazu die Embedding-Kennzahlen (max. Chain, physikalische Qubits).

Alles 0 QPU. Penalties kommen aus dem neuesten penalty_tuning_cell-Lauf.

Aufruf:
  python run.py [--no-filter] [--seeds=42,0,1] [--emb_timeout=20] [--zephyr_m=6]
                [--A=.. --B=.. --M=..]
Output: results/instance_audit_cell/<timestamp>/ (audit.json/csv/table)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SRC = ROOT / "src"
for p in (SRC / "sa", SRC / "sat", SRC / "heuristics", SRC,
          ROOT / "experiments" / "solution_verifier"):
    sys.path.insert(0, str(p))

from instance_audit.audit_core import run_audit  # noqa: E402

if __name__ == "__main__":
    run_audit("cell")
