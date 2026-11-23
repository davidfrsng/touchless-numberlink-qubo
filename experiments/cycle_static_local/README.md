# CEGAR on the lowest-energy reads of failed runs (cycle_static_local)

Does forbidding cycles help when a run does **not** reach the ground state?
In the main run (`final_experiment`) CEGAR only acts on reads at `E_min` and
never triggers, because every instance has exactly one ground state, the
solution. The lowest-energy reads of failed runs, however, often contain
genuine cycles. This experiment applies CEGAR to exactly these cycles and
compares it with a **control** that resamples equally often without cycle
terms, so a gain can be attributed to the cycle term rather than to the
additional reads.

## Design

| Item | Setting |
|---|---|
| base | iteration 1 of every run = the stored SampleSet of the main run (`2026-10-18_17-59-00`); QUBO, embedding and parameters identical |
| scope | every failed run (`no_ground_state`) of SA cell/edge and of QA cell/edge at 400 µs |
| trigger | genuine cycles (`find_genuine_cycles`) in **all distinct lowest-energy reads** of the previous iteration, deduplicated |
| CEGAR branch | base QUBO + one cycle term per cycle not yet penalised (P = A, cascade M_ros = 2P), resample |
| control branch | base QUBO without cycle terms, resampled in every iteration |
| iteration rule | `ITERATION_RULE = "fixed"`: both branches always run all iterations 2..10 in lockstep, with no stop at a solution or without a new cycle (equal budget); a branch counts as solved from its first solved iteration. Runs up to 2026-11-14 used `with_cegar`: CEGAR stopped at a solution, at iteration 10 or after two iterations without a new cycle, and the control stopped at its own solution **and whenever CEGAR stopped**, so it got no further iterations once CEGAR had solved a run, which favoured CEGAR when counting solved runs |
| iterations | at most 10 per run, iteration 1 included |
| re-embedding (QA) | per iteration, warm start from the branch's previous embedding, parameters and seeds as in the main run |
| SA | seed `42 + r + 1000(i − 1)`, same seed in both branches; beta range fixed to the default range of the **base** QUBO in both branches |
| energies | stored on the base QUBO in every iteration, so both branches are compared without cycle penalties |
| reads, sweeps, chain strength | as in the main run: QA 1000 reads, SA 100 reads × 32000 sweeps, `uniform_torque_compensation` on the spin form |

Iteration 1 is reused, not resampled; for SA it is seed-identical, for QA it is
a valid sample from exactly the same setup. The new QA iterations run on a later
QPU calibration than iteration 1, which affects both branches equally.

```
it = 1: SampleSet of the main run (base QUBO)
        Z = genuine cycles in the lowest-energy reads
        Z empty -> no_trigger
CEGAR:  Q = base + H_cycle(Z)
for it = 2 .. 10 (always, both branches):
    CEGAR:   sample on Q
             valid read at E_min                 -> solved (kept from the first solved iteration)
             it < 10: new cycles in the lowest-energy reads -> Q += H_cycle(new cycles)
             it = 10 and never solved            -> exhausted
    control: sample on the base QUBO
             valid read at E_min                 -> solved (kept), otherwise unsolved
QA: CEGAR QUBO no longer embeddable -> reembed_failed (only CEGAR stops)
```

Any energy below `E_min`, any valid read different from the reference solution
and any change of `E_min` by a cycle term is a code error and aborts the run.

## Runs

| Run directory (`results/cycle_static_local/`) | Arms used | Iteration rule |
|---|---|---|
| `2026-11-14_16-03-10_job228753` | SA cell | `fixed` |
| `2026-11-14_16-03-10_job228754` | SA edge | `fixed` |

With identical seeds, these SA runs reproduce the earlier SA runs bit by bit on
every iteration both share (checked), so only the control's missing iterations
were added. The QA arms ran only once (`2026-10-19_15-19-14`) with the earlier
rule `with_cegar`, in which the control also stopped whenever CEGAR stopped; no
QPU time was left for a rerun, so they are used neither in the dataset nor in
the paper.

## Results

Runs with a trigger; a branch counts as solved if one of its iterations has a
valid read at `E_min`. `p`: Wilcoxon signed-rank over the per-instance success
rates (paired, uncorrected).

| Arm | rule | failed runs | with trigger | solved CEGAR | solved control | only CEGAR / only control | instances CEGAR / control better | p |
|---|---|---|---|---|---|---|---|---|
| SA cell | `fixed` | 581 | 555 | 192 | 147 | 68 / 23 | 22 / 3 | 0.0004 |
| SA edge | `fixed` | 207 | 201 | 109 | 120 | 10 / 21 | 4 / 9 | 0.055 |

CEGAR improves SA on the cell encoding, but not on the edge encoding: there,
the penalized cycles do not come back, but new cycles at other places or in
other colours keep appearing. Cycles, ARPD and TTS99 per arm are in
`results/final_dataset_analysis/cegar_vs_control/` and `report.md`.

## Running

```bash
# on the cluster (needs the raw data of the main run)
cd slurm && mkdir -p logs
sbatch cycle_static_local.sbatch                          # all arms
sbatch cycle_static_local.sbatch --resume=<timestamp>     # continue after an interruption
sbatch cycle_static_local.sbatch --arms=sa_cell           # selected arms

# locally without QPU
python experiments/cycle_static_local/run.py --mock-qpu --instances=6x6_normal_v12,5x6_normal_v1 --run_indices=0,1,2
```

Phases: `env`, `setup` (check the base run, determine triggers, QPU
estimate), `sa` (parallel), `qa` (round by round: re-embedding in parallel, QPU
calls sequential), `finalize`. `--resume` continues QA within a run
(`iterations_<arm>.jsonl`). Exit codes as in `final_experiment`.

## Output

`results/cycle_static_local/<timestamp>/`

| File | Contents |
|---|---|
| `config.json`, `environment.json`, `base_config.json` | parameters, environment, configuration and record hashes of the base run |
| `manifest.json`, `preflight.json`, `hardware_graph.json` | taken over from the base run |
| `triggers_<arm>.jsonl` | per failed base run: lowest-energy reads and the cycles found |
| `runs_<arm>.jsonl` | per failed base run: `no_trigger` or both branches with all iterations (energies, base energies, `p_gs`, cycles, QUBO size, QA timing, embedding) |
| `iterations_<arm>.jsonl` | QA: one record per (run, branch, iteration), used by `--resume` |
| `raw/` | every SampleSet and every QA embedding |
| `budget_estimate.json`, `summary.json.gz`, `log.txt` | estimate, merged records, log |

## Tests

- `tests/test_core.py`: branch schedule, cycles in the lowest-energy reads,
  cycle terms keep `E_min`, status logic, resume from records, triggers on
  real data of the main run.
- `tests/check_run.py <run_dir>`: completeness, number of iterations per branch,
  status logic (for the run's iteration rule), every metric recomputed from the
  raw data (CEGAR QUBO rebuilt independently with the run's cycle term), seeds,
  annealing time, embedding coverage; runs automatically at the end of the
  Slurm job.

The variant with the logarithmic cycle term is
[`cycle_static_log`](../cycle_static_log/README.md) (`--cycle_term=log`).
