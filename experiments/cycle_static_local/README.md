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
| stop without new cycle | if an iteration yields no new cycle, exactly one more iteration follows; if that one yields none either, the branch ends |
| control branch | base QUBO without cycle terms, resampled in iteration `i` exactly when CEGAR runs iteration `i`; stops at its first solution |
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
for it = 2 .. 10 while CEGAR is not finished:
    CEGAR:   sample on Q
             valid read at E_min                 -> solved
             it = 10                             -> exhausted
             new cycles in the lowest-energy reads -> Q += H_cycle(new cycles)
             no new cycle twice in a row         -> no_cycle / no_new_cycle
    control: (if not solved yet) sample on the base QUBO
             valid read at E_min                 -> solved
QA: CEGAR QUBO no longer embeddable -> reembed_failed (control skips that iteration)
```

Any energy below `E_min`, any valid read different from the reference solution
and any change of `E_min` by a cycle term is a code error and aborts the run.

## Runs

| Run directory (`results/cycle_static_local/`) | Arms used |
|---|---|
| `2026-10-19_15-19-14` | QA cell, QA edge |
| `2026-10-20_13-38-17_job224682` | SA cell |
| `2026-10-20_13-38-17_job224683` | SA edge |

The SA arms of the first run used the automatic beta range of the CEGAR QUBO,
which the cycle terms shifted; they were rerun with the fixed base-QUBO range.
The first run's SA arms remain in the dataset as a sensitivity variant
(`sa_temperature = auto`, `primary = false`).

## Results

Runs with a trigger; solved runs per branch (run level, exact McNemar):

| Arm | failed runs | with trigger | solved CEGAR | solved control | only CEGAR / only control | p |
|---|---|---|---|---|---|---|
| SA cell | 581 | 555 | 174 | 91 | 107 / 24 | 1e-13 |
| SA edge | 207 | 201 | 107 | 87 | 43 / 23 | 0.019 |
| QA cell | 827 | 180 | 3 | 0 | 3 / 0 | 0.25 |
| QA edge | 744 | 176 | 16 | 6 | 11 / 1 | 0.006 |

Paired per instance, the advantage is significant for SA and not for QA; all
instance-level tests, cycles, ARPD and TTS99 are in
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
- `tests/check_run.py <run_dir>`: completeness, lockstep of the branches, status
  logic, every metric recomputed from the raw data (CEGAR QUBO rebuilt
  independently), seeds, annealing time, embedding coverage; runs
  automatically at the end of the Slurm job.
