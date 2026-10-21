# Penalty tuning (edge)

Grid search of the QUBO penalty weights of the edge encoding with simulated
annealing (no QPU). The edge encoding has no Rosenberg term: both penalty terms
are non-negative and zero exactly at a valid solution, so the solution is the
ground state for every `A, B > 0`; only the ratio `A : B` shapes the landscape.

| Weight | Grid |
|---|---|
| A | 0.5, 1, 2, 3, 4, 6, 8, 12 |
| B | 1, 2, 4 |

Metrics and selection as in [`penalty_tuning_cell`](../penalty_tuning_cell).
Result used in the paper: **A = 1, B = 1**, for SA and QA.

```bash
python experiments/penalty_tuning_edge/run.py [--sa_reads=1000] [--sa_sweeps=1000] [--no-filter]
```

Output: `results/penalty_tuning_edge/<timestamp>/` (`summary.json`,
`best_penalty.json`).
