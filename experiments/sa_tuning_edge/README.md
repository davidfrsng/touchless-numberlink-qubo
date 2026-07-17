# SA Tuning (Edge)

SA-Hyperparameter-Tuning (edge-Encoding) mit TRAIN/TEST-Generalisierung,
0 QPU. Edge-Fork von sa_tuning_cell mit identischer Tuning-Mechanik - nur
Encoding und Strafparameter unterscheiden sich (kein M). Penalties sind fix
aus penalty_tuning_edge; Solver ist neal (SimulatedAnnealingSampler, CPU).

## Aufruf

```bash
python run.py [--KEY=VALUE ...]
```

Output: `results/sa_tuning_edge/<timestamp>/` (summary.json mit best_config).
