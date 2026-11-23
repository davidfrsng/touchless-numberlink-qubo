# CEGAR forbidding every cycle in all colours (cycle_static_log_allcolors)

Same experiment as [`cycle_static_log`](../cycle_static_log/README.md) (logarithmic
cycle term), restricted to the **edge encoding**, with one difference: a detected
loop is forbidden not only in the colour in which it was found, but in **every
colour** in which all its edges have a variable after preprocessing. Three
detected loops on an instance with five colours thus give up to fifteen cycle
terms. Base run, failed runs, triggers, iteration rule (both branches always run
iterations 2..10), SA seeds, fixed base-QUBO beta range and the control branch
are identical.

**Why.** In `cycle_static_local` and `cycle_static_log`, the penalized cycles of
the edge encoding almost never come back, but new cycles at other places or in
other colours keep appearing, and CEGAR solves no more failed runs than the
control. Forbidding a loop in all colours at once tests whether the colour
switches are what keeps the cycles alive.

**Correctness.** A closed loop of one colour is never part of a valid solution,
in any colour, so every added term vanishes on the solution and `E_min` is
unchanged (checked for every added term at runtime).

## Implementation

`cycle_static_local.core.expand_all_colors` turns each detected cycle into one
cycle per colour (same grid edges, the edge variables of that colour; a colour
is skipped if one of the edges has no variable in it). The order is the found
colour first, then the others in ascending order; already penalized cycles are
skipped. The trigger cycles of iteration 1 are expanded in the same way.
`run.py` passes every option to `experiments/cycle_static_local/run.py` with
`--cycle_term=log --cycle_colors=all`.

## Running

```bash
python experiments/cycle_static_local/tests/test_core.py        # includes test_all_colors_edge
cd slurm && sbatch cycle_static_log_allcolors.sbatch --arms=sa_edge
```

Results go to `results/cycle_static_log_allcolors/<timestamp>_job<id>/` and are
checked by `experiments/cycle_static_local/tests/check_run.py` (which rebuilds the
CEGAR QUBO with the same expansion).

## Run and results

| Arm | Run | Failed runs with trigger | Solved: CEGAR (log, all colours) | Solved: control | Instances CEGAR / control better | p |
|---|---|---|---|---|---|---|
| SA edge | `results/cycle_static_log_allcolors/2026-11-15_17-46-32_job228942` | 201 | 65 | 120 | 3 / 19 | < 0.001 (9.0e-5) |

Solved within ten iterations; `p`: two-sided Wilcoxon over the per-instance success
rates (uncorrected). Forbidding every loop in all colours lowers the success rate
significantly (with one colour: 109 with the cascade, 112 with the log term). The
best reads of the CEGAR branch (lowest base energy up to iteration 10) have
significantly more violations than those of the control: degree 7.83 vs. 4.47,
coverage 1.04 vs. 0.57, genuine cycles 0.34 vs. 0.22 (mean over the 33 instances,
Wilcoxon p < 0.001 each). The run is part of the joined dataset
(`cycle_variant = 'log_allcolors'`); figures in
`results/final_dataset_analysis/cegar_log_allcolors_vs_control/` and
`results/final_dataset_analysis/cegar_variants/`.
