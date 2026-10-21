# Penalty tuning (cell)

Grid search of the QUBO penalty weights of the cell encoding with simulated
annealing (no QPU). The penalty scale depends only on the maximum neighbourhood
degree of the grid (at most 4), so three small to medium instances suffice.

| Weight | Grid |
|---|---|
| A | 1, 2, 4, 6, 9, 12, 20 |
| B | 1, 2, 4 |
| M (Rosenberg) | 1, 4, 5, 8, 12 |

Per combination and instance: `hit_ground` (SA finds a valid solution at
`E_min`), the normalised gap `(E_best_invalid − E_min) / coupling_range` and the
SA success rate. Selection: among the combinations with `hit_ground` on all
instances, the one with the largest mean normalised gap. The grid also shows
the bound `M ≥ 4B` (every combination with `M < 4B` fails).

Result used in the paper: **A = 2, B = 1, M = 4**, for SA and QA.

```bash
python experiments/penalty_tuning_cell/run.py [--sa_reads=1000] [--sa_sweeps=1000] [--no-filter]
```

Output: `results/penalty_tuning_cell/<timestamp>/` (`summary.json` with the full
grid, `best_penalty.json`, heatmaps). The SA and QA tuning read the newest
`best_penalty.json` automatically.
