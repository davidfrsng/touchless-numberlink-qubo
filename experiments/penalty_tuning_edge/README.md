# Penalty Tuning (Edge)

Grid-Sweep der QUBO-Strafparameter (A, B) fuer das edge-Encoding mit
Simulated Annealing - rein klassisch, 0 QPU. Edge-Pendant zu
penalty_tuning_cell: das edge-Encoding hat kein M (kein Rosenberg-Term),
jede gueltige Loesung ist fuer A,B > 0 Grundzustand - getunt wird nur das
Verhaeltnis A:B. Ergebnis gilt encoding-weit fuer QA und SA.

## Aufruf

```bash
python run.py [--n_instances=3] [--sa_reads=..] [--sa_sweeps=..] [--no-filter]
```

Output: `results/penalty_tuning_edge/<timestamp>/` (Grid-Tabelle, best_penalty).
