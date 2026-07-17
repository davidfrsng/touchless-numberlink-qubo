# Penalty Tuning (Cell)

Grid-Sweep der QUBO-Strafparameter (A, B, M) fuer das cell-Encoding mit
Simulated Annealing - rein klassisch, 0 QPU. Die Grid-Tabelle belegt
zugleich die Schranke M > 4B. Die Penalty-Skala ist instanz-unabhaengig;
das Ergebnis (best_penalty) gilt encoding-weit fuer QA und SA und wird von
den Tuning-/Vergleichs-Experimenten automatisch eingelesen.

## Aufruf

```bash
python run.py [--n_instances=3] [--sa_reads=..] [--sa_sweeps=..] [--no-filter]
```

Output: `results/penalty_tuning_cell/<timestamp>/` (Grid-Tabelle, best_penalty).
