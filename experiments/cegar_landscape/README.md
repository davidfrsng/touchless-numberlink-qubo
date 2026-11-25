# Energy landscape of the CEGAR QUBOs (cegar_landscape)

Check of the explanation in Sec. 6.5 of the paper. The check itself is not reported in
the paper:

> Presumably, each cycle term trades a removed trap for a more rugged energy
> landscape, which pays off for the few short terms of the cell encoding but not for
> the many long terms of the edge encoding.

No QPU access and no new sampling are needed. For every triggered SA cycle run of the
joined dataset (CEGAR-C, CEGAR-L, CEGAR-LA), the QUBOs of the CEGAR branch are rebuilt
exactly as in the run, with `cycle_static_local.core.RunState`. Each one is the base
QUBO plus the recorded cycle terms, and `E_min` is checked when each term is added. The
number of variables must match the run record.

## Measurements

| Part | What | QUBOs compared |
|---|---|---|
| A | recorded reads per iteration: ARPD of the mean read on the base QUBO, distinct lowest-energy reads, new cycle terms per iteration | CEGAR vs. control branch |
| B | **trap** = lowest-energy read of iteration 1 with a genuine cycle (the state that triggered CEGAR): energy lift by the cycle terms, whether it is still a 1-flip local minimum, and where a steepest descent from it ends | base QUBO vs. QUBO with the trigger terms |
| B2 | **basin of the trap**: k = 4, 8 random logical flips away from the trap, then steepest descent (200 per k); fraction back in the trap, below the trap energy, at the solution | base QUBO vs. QUBO with the trigger terms |
| C | **ruggedness**: funnel = steepest descents from the solution with k = 4, 8, 16 random logical flips that return to the solution (200 per k); random-walk autocorrelation length per variable (Weinberger, 3 walks × 4000 flips); descents from 200 random states | base QUBO vs. final CEGAR QUBO of the run |

Local minima are 1-flip local minima (`dwave.samplers.SteepestDescentSolver`). The
same random flips are used for both QUBOs of a pair. Comparisons are paired per
instance (mean over the runs of an instance) and use a two-sided Wilcoxon test. Cell
vs. edge uses a one-sided Mann-Whitney test.

## Criteria (fixed before the full run)

The sentence counts as supported if, per encoding and variant:

- **V0** (sanity): the trap is lifted by at least P in every run.
- **V1 removed trap**: after 8 random flips, the descents return to the trap less
  often with the trigger terms than without (p < 0.01). V1a additionally reports
  whether the trap stops being a 1-flip local minimum (strict removal). The smoke test
  already showed that it stays one: the terms lift the trap, but a single flip out of
  it costs more than P.
- **V2 more rugged**: with the final cycle terms, the funnel to the solution (k = 8) is
  weaker (p < 0.01) or the autocorrelation length per variable is shorter (p < 0.01).
- **V3 trade-off cell vs. edge**: the ruggedness cost (drop of the funnel, k = 8, or of
  the autocorrelation length) is larger for edge than for cell (p < 0.05).

The sentence is fully supported if V1 holds in both encodings, V2 holds at least for
edge, and V3 holds. If V1 or V2 fails, the explanation in the paper is not supported by
the landscape and should be weakened or removed.

## Running

```bash
python experiments/cegar_landscape/run.py --workers=12                  # compute + analyze
python experiments/cegar_landscape/run.py --phase=analyze --run=<ts>    # analyze again
python experiments/cegar_landscape/run.py --workers=4 --max_runs=3      # small test
sbatch slurm/cegar_landscape.sbatch                                     # CIP cluster
```

The experiment needs `results/dataset`.

## Output: `results/cegar_landscape/<timestamp>/`

| File | Contents |
|---|---|
| `report.md` | verdict and all tables |
| `config.json` | parameters, code version, SHA-256 of the dataset manifest |
| `runs.jsonl.gz` | one record per triggered run with all measurements |
| `A_iteration_curves.csv`, `A_last_iteration_tests.csv` | part A |
| `B_trap.csv`, `B2_trap_basin.csv` | parts B and B2 |
| `C_ruggedness.csv`, `C_per_instance.csv`, `C_cell_vs_edge.csv` | part C |
| `1_existing_data_arpd_mean_read.png` | ARPD of the mean read over the iterations, CEGAR vs. control |
| `2_trap_descent.png` | where the steepest descent from the trap ends |
| `3_funnel.png` | funnel to the solution vs. number of random flips |
| `4_correlation_length.png` | autocorrelation length per variable, base vs. CEGAR |

## Result (run `2026-11-24_12-37-59`, 1713 triggered runs)

The sentence is **not supported** in its current form:

- **Trap lifted, not removed.** The cycle terms lift the trap by at least P in every
  run (V0), but the trap stays a 1-flip local minimum in every run (V1a). After 8 random
  flips, steepest descent returns to the trap as often or slightly *more* often with
  the terms (cell CEGAR-C 0.878 -> 0.886, edge 0.792 -> 0.821). Only CEGAR-L edge
  returns less often (0.795 -> 0.781). No descent from the trap reaches the solution.
  V1 therefore fails except for CEGAR-L edge.
- **Not more rugged around the solution.** The funnel to the solution gets *stronger*
  with the final cycle terms in every variant (k = 8: cell CEGAR-C 0.888 -> 0.907,
  edge 0.889 -> 0.901, all p < 0.001). The autocorrelation length per variable is
  shorter only for CEGAR-C edge (0.440 -> 0.402, p = 0.004). Descents from random
  states end at higher base energies with the terms (cell CEGAR-C ARPD 155 -> 178 %,
  edge 10.9 -> 15.7 %), except CEGAR-L cell. V2 fails, apart from these partial signs.
- **Cell vs. edge.** The funnel gain is smaller and the autocorrelation drop larger for
  edge than for cell (V3 holds for CEGAR-C). The final CEGAR QUBO is 1.13x the base
  QUBO for cell and 2.03x for edge.
- **Recorded reads (A).** In the last iteration, the CEGAR branch ends at a higher mean
  base energy than the control (cell 11.4 -> 12.9 %, edge 2.03 -> 2.48 %, ARPD of the
  mean read). It has fewer distinct lowest-energy reads.

Interpretation (not a causal analysis): at the level of 1-flip local minima, a cycle
term does not remove the trap and does not make the landscape more rugged. It lifts the
energy of the forbidden configuration, so its effect on SA is energetic (a lower
Boltzmann weight of the trap at finite temperature), not a change of the barriers. The
cell/edge difference matches the size of the added terms.
