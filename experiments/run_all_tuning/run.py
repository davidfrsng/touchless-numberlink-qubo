"""Komplettes Tuning (cell + edge) in einem Lauf: Penalty -> SA -> QA.

Reihenfolge ist zwingend: SA- und QA-Tuning lesen die beste Penalty automatisch
aus dem neuesten penalty_tuning_<enc>-Lauf, also muss Penalty zuerst laufen.
Penalty- und SA-Tuning sind klassisch (0 QPU); nur das QA-Tuning nutzt die QPU.

Aufruf:  python experiments/run_all_tuning/run.py [--skip_edge]
  --skip_edge: nur cell-Stufen (Penalty/SA/QA cell); edge wird uebersprungen
               (z.B. wenn edge bereits getunt vorliegt).
"""
import sys
import subprocess
from pathlib import Path

# Liegt in experiments/run_all_tuning/, die Stufen sind Geschwisterordner.
BASE = Path(__file__).resolve().parent.parent

# (Label, Skriptpfad) in Ausfuehrungsreihenfolge.
STAGES = [
    ("Penalty cell", "penalty_tuning_cell/run.py"),
    ("Penalty edge", "penalty_tuning_edge/run.py"),
    ("SA cell",      "sa_tuning_cell/run.py"),
    ("SA edge",      "sa_tuning_edge/run.py"),
    ("QA cell",      "qa_tuning_cell/run.py"),
    ("QA edge",      "qa_tuning_edge/run.py"),
]


def main():
    skip_edge = "--skip_edge" in sys.argv
    stages = [(lbl, rel) for lbl, rel in STAGES
              if not (skip_edge and "edge" in rel)]
    print(f">>> {len(stages)} Stufen"
          + (" (edge uebersprungen)" if skip_edge else ""), flush=True)
    for label, rel in stages:
        print(f"\n{'='*70}\n>>> {label}  ({rel})\n{'='*70}", flush=True)
        r = subprocess.run([sys.executable, "-u", str(BASE / rel)])
        if r.returncode != 0:
            print(f"[X] '{label}' mit Code {r.returncode} beendet - Abbruch.",
                  flush=True)
            sys.exit(r.returncode)
    print(f"\n[run_all_tuning] {len(stages)} Stufen fertig.", flush=True)


if __name__ == "__main__":
    main()
