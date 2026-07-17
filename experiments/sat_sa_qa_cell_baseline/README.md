# SAT/SA/QA Cell Baseline

Das erste BA-Experiment (Proof of Concept): EINE 4x4-Instanz wird mit dem
Baseline-Modell (cell-Encoding, A=1/B=1/M=5) nacheinander mit SAT (1 Lauf),
SA (3 Laeufe) und QA (3 Laeufe, QPU) geloest - dasselbe QUBO und derselbe
Preprocessing-Filter fuer alle drei Solver.

## Aufruf

```bash
python run.py [--KEY=VALUE ...]
```

Output: `results/sat_sa_qa_cell_baseline/<timestamp>/` (summary.json, Plots
via `src/sat_sa_qa_cell_baseline/visualize.py`).
