"""Faehrt die zusaetzlichen QA-loesbaren Instanzen (NICHT im 60er-INSTANCES-Satz),
bei denen edge-QA im limitations_edge-Lauf eine Loesung fand (success>0). Nutzt
cell_vs_edge_qa/run.py mit denselben hardcodierten getunten Parametern und
num_runs=10. Ergebnis landet in einem eigenen Lauf-Ordner (mergebar mit dem
Haupt-Lauf).

Aufruf:  python run_extra.py
"""
import sys
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP_DIR = HERE.parents[1] / "experiments" / "cell_vs_edge_qa"

# 12 zusaetzliche, QA-loesbare Instanzen (edge success>0, Stand limitations_edge).
EXTRA = [
    "data/5x5/normal/v10.py",
    "data/5x5/normal/v17.py",
    "data/5x5/normal/v19.py",
    "data/5x5/normal/v3.py",
    "data/5x5/normal/v5.py",
    "data/5x5/normal/v8.py",
    "data/5x5/normal/v11.py",
    "data/5x5/normal/v15.py",
    "data/6x6/normal/v4.py",
    "data/6x6/normal/v16.py",
    "data/6x6/normal/v20.py",
    "data/6x6/normal/v13.py",
]

if __name__ == "__main__":
    subprocess.run([sys.executable, "-u", str(EXP_DIR / "run.py"), *EXTRA])
