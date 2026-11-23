# CEGAR with a logarithmic cycle term (cycle_static_log)

Same experiment as [`cycle_static_local`](../cycle_static_local/README.md), with
one difference: the CEGAR branch forbids a detected cycle with a term that needs
far fewer auxiliary variables. Everything else is identical: base run, failed
runs, triggers, the iteration rule (both branches always run iterations 2..10),
SA seeds, the fixed base-QUBO beta range and the control branch. The control
branch never contains a cycle term, so it is the same as in `cycle_static_local`.

## Cycle term

For a detected cycle with variables `z_1..z_r` (cells or edges of one colour):

| | `cycle_static_local` (cascade) | `cycle_static_log` |
|---|---|---|
| term | `P * prod z_i` via a Rosenberg cascade, `M_ros = 2P` | `P/2 * x (x - 1)`, `x = sum z_i - 2t`, `t = sum_j c_j a_j` |
| auxiliaries | `r - 1` | `ceil(log2 r) - 1` |
| couplings | `3 (r - 1)` | `r (r - 1)/2 + r m + m (m - 1)/2` |
| code | `qubo.add_cycle_penalty` | `qubo.cycle_log.add_cycle_penalty_log` |

The coefficients `c = (1, 2, ..., 2^(m-2), K - (2^(m-1) - 1))` with `K = r/2 - 1`
let `t` take exactly the values `0..K`. If not all `r` variables are 1, `t` can
make `x` 0 or 1 and the term vanishes; if all are 1, `x >= 2` and the term costs
at least `P`. So `E_min` is unchanged and a valid solution keeps energy `E_min`
(checked for every added term at runtime). Every cycle on a grid has an even
length, which the construction needs. Plain powers of two as coefficients would
let `t` reach `r/2` for some `r` (e.g. `r = 6`) and leave the full cycle
unpenalized.

## Running

```bash
# tests
python experiments/cycle_static_log/tests/test_log_term.py      # exhaustive, r = 4..16
python experiments/cycle_static_local/tests/test_core.py        # shared core, both terms
# on the cluster (SA only; one job per arm)
cd slurm && sbatch cycle_static_log.sbatch --arms=sa_edge
cd slurm && sbatch cycle_static_log.sbatch --arms=sa_cell
```

`run.py` passes every option to `experiments/cycle_static_local/run.py` with
`--cycle_term=log`; results go to `results/cycle_static_log/<timestamp>_job<id>/`
and are checked by `experiments/cycle_static_local/tests/check_run.py`.

## Runs and results

| Arm | Run | Failed runs with trigger | Solved: CEGAR (log) | Solved: control | Instances CEGAR / control better | p |
|---|---|---|---|---|---|---|
| SA cell | `results/cycle_static_log/2026-11-15_13-03-57_job228885` | 555 | 184 | 147 | 19 / 3 | 0.005 |
| SA edge | `results/cycle_static_log/2026-11-15_13-07-26_job228884` | 201 | 112 | 120 | 4 / 10 | 0.055 |

Solved within ten iterations; `p`: two-sided Wilcoxon over the per-instance success
rates (uncorrected). For comparison, the cascade of `cycle_static_local` solves 192
(cell) and 109 (edge) of the same runs with the same control. Both runs are part
of the joined dataset (`cycle_variant = 'log'`); figures in
`results/final_dataset_analysis/cegar_log_vs_control/` and, with all variants in one
plot, `results/final_dataset_analysis/cegar_variants/`.
