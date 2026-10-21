# Cycle proof of concept (RQ4)

Proof of concept for the cycle handling (CEGAR) on **one** instance,
`data/6x5/normal/v1.py` (self-created). It shows that a configuration with a
disconnected cycle has the same energy as the solution — the QUBO cannot
distinguish them — and that the cycle term removes it.

## Why this instance

SAT enumeration of all ground states (all penalty terms zero, with
preprocessing):

| Encoding | valid | with cycle | relaxed (path touches itself) |
|---|---|---|---|
| cell | 1 | 1 | 0 |
| edge | 1 | 4 | 4 |

On the 103 benchmark instances the solution is the only ground state, so
cycles at `E_min` never occur there.

## Two measurements

**1. Base QUBO vs. QUBO with cycle terms (`control.py`).** The second QUBO
contains the cycle terms of **all** cyclic ground states of the enumeration
(cell: 1 cycle, edge: 4), i.e. the final state of a converged CEGAR loop. Both
QUBOs get the same number of reads, alternating in batches (SA: seeds
`5000 + b` / `6000 + b`, 100 reads per batch; QA: one call of 1000 reads per
batch). Counted per batch and read-level one-sided Fisher exact tests:

| Metric | Meaning |
|---|---|
| reads with a forbidden cycle (any energy) | does the term remove the cycles? (main metric) |
| reads at `E_min` by class (valid / cycle / relaxed) | is a reached ground state also a solution? |
| reads with the valid solution | does the solver find the solution more often? |

**2. CEGAR vs. paired control per run (`run.py`).** The corrected CEGAR loop of
the main experiment ([`METHODS.md`](../final_experiment/METHODS.md),
Section 7) with at most 5 iterations. The control shares iteration 1 and then
resamples the base QUBO whenever CEGAR runs an iteration (SA: same seed; QA:
warm-start re-embedding) until it is solved. "Answer valid": CEGAR = solved;
control = the lowest-energy read over its iterations is valid. Exact McNemar
test over the runs.

## Parameters (as in the main experiment)

| | A | B | M | P | cs | SA | QA |
|---|---|---|---|---|---|---|---|
| cell | 2 | 1 | 4 | 2 | 1.2 | 100 reads × 32000 sweeps | 1000 reads, 400 µs |
| edge | 1 | 1 | — | 1 | 1.6 | 100 reads × 32000 sweeps | 1000 reads, 400 µs |

Final measurement (`slurm/cycle_poc_full.sbatch`): `control.py` with 10,000
(SA) and 50,000 (QA) reads per QUBO, `run.py` with 100 runs per arm. SA seed
`42 + r + 1000(it − 1)`; QA on `Advantage2_system1`, best embedding of seeds
0–4, cascade `M_ros = 2P`.

## Results

| Solver | Encoding | reads at `E_min` that are cycles: base | with term | p | reads with a forbidden cycle: base | with term | p | runs with valid answer: CEGAR / control | p |
|---|---|---|---|---|---|---|---|---|---|
| SA | cell | 150 of 178 | 0 of 66 | 1.6e-37 | 2304 / 10000 | 312 / 10000 | < 1e-300 | 55 / 16 | 3.6e-12 |
| SA | edge | 1718 of 4071 | 0 of 3528 | < 1e-300 | 3391 / 10000 | 51 / 10000 | < 1e-300 | 100 / 16 | 1.0e-25 |
| QA | cell | 0 of 0 | 0 of 0 | – | 1490 / 50000 | 1500 / 50000 | 0.58 | 0 / 0 | 1.0 |
| QA | edge | 0 of 0 | 0 of 0 | – | 354 / 50000 | 719 / 50000 | 1.0 | 0 / 0 | 1.0 |

Under SA, most reads that reach `E_min` are cycles without the term and none
with it, and CEGAR turns a reached ground state into a solution. QA never
reaches `E_min` on this instance, so the cycle term has no effect there.
Figures, per-batch data and tables: `results/final_dataset_analysis/cycle_6x5_PoC/`.

## Running

```bash
python experiments/cycle_PoC/control.py --qubo=cell --solver=sa --reads=10000
python experiments/cycle_PoC/control.py --qubo=edge --solver=qa --reads=50000   # QPU
python experiments/cycle_PoC/run.py --qubo=cell --solver=sa --num_runs=100
python experiments/cycle_PoC/run.py --qubo=edge --solver=qa --num_runs=100      # QPU
python experiments/cycle_PoC/analysis.py                                        # figures and tables
```

`--mock-qpu` tests the QA path without a token. Further overrides:
`--sa_reads`, `--qa_reads`, `--annealing_time_us`, `--cycle_max_iter`,
`--seed_base`, `--A/--B/--M`, `--no-filter`.

## Output

```
results/cycle_PoC/6x5/v1/<encoding>_<solver>/<timestamp>/summary.json
    parameters, E_min, per run every iteration: ground-state reads by class
    (via num_occurrences), cycle terms added, QUBO size; QA: QPU time,
    chain breaks, embedding; control branch
results/cycle_PoC/6x5/v1/control_<encoding>_<solver>/<timestamp>/summary.json
    forbidden cycles, QUBO sizes, embeddings (QA), counts per batch and in total
```

The eight summaries of the final measurement are versioned in `results/`.
