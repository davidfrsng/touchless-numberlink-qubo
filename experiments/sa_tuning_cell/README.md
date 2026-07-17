# SA Tuning (Cell)

SA-Hyperparameter-Tuning (cell-Encoding) mit TRAIN/TEST-Generalisierung,
0 QPU. Getunt wird genau eine Achse: die Aufteilung num_reads x num_sweeps
entlang einer Iso-Compute-Kurve (Produkt konstant). Penalties sind fix aus
penalty_tuning_cell; Solver ist neal (SimulatedAnnealingSampler, CPU).

## Aufruf

```bash
python run.py [--KEY=VALUE ...]
```

Output: `results/sa_tuning_cell/<timestamp>/` (summary.json mit best_config).
