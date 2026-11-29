# Touchless Numberlink as a QUBO: Dynamic Cycle Elimination for Formal Correctness and Solution Quality

This repository contains the code, instances and analysis of the paper. It
formulates **Touchless Numberlink**, a variant of the puzzle behind the game
Flow Free, as a QUBO in two encodings (*cell* and
*edge*), solves it with **simulated annealing** (SA, `dwave-samplers`) and
**quantum annealing** (QA, D-Wave `Advantage2_system1`), uses a **SAT**
solver (Glucose3) as exact reference, and removes disconnected cycles with
**CEGAR** (counterexample-guided abstraction refinement).

**Main result: CEGAR for solution quality.** A cycle never occurs in a valid
solution, so it can be forbidden at any energy without excluding a solution or
changing the minimum energy. Applied to failed simulated annealing runs, these
cycle terms solve significantly more runs than a paired control that only
resamples (cell encoding: 192 vs. 147 of 555 failed runs; no gain in the edge
encoding). Experiment:
[`experiments/cycle_static_local`](experiments/cycle_static_local), results:
[`results/final_dataset_analysis/cegar_vs_control`](results/final_dataset_analysis/cegar_vs_control).

| Paper section | Experiment |
|---|---|
| CEGAR for Solution Quality, CEGAR-C | [`experiments/cycle_static_local`](experiments/cycle_static_local) (CEGAR on failed runs vs. a paired control) |
| CEGAR-L (logarithmic cycle term) | [`experiments/cycle_static_log`](experiments/cycle_static_log) (same experiment) |
| CEGAR-LA (logarithmic term, each cycle in all colours, edge) | [`experiments/cycle_static_log_allcolors`](experiments/cycle_static_log_allcolors) |
| CEGAR for Formal Correctness | [`experiments/cycle_PoC`](experiments/cycle_PoC) (ground state contains a cycle) |
| Cell vs. Edge Encoding | [`experiments/final_experiment`](experiments/final_experiment) |
| SA and QA at the Tested Settings | [`experiments/final_experiment`](experiments/final_experiment) |
| Hyperparameters (penalties, SA, QA) | [`experiments/*_tuning_*`](experiments/run_all_tuning) |

The results on the benchmark (cell vs. edge, CEGAR for solution quality, SA and QA)
are computed from one joined dataset
([`experiments/dataset`](experiments/dataset)); the resulting figures and tables
are in [`results/final_dataset_analysis`](results/final_dataset_analysis). The cycle
proof of concept (CEGAR for formal correctness) is not part of the dataset; it is
evaluated from the summaries in [`results/cycle_PoC`](results/cycle_PoC) by
`experiments/cycle_PoC/analysis.py`.

---

## Installation

```bash
git clone https://github.com/davidfrsng/touchless-numberlink-qubo.git && cd touchless-numberlink-qubo
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

All runs of the paper used Python 3.12.3 with the exact package versions in
`requirements.txt`. On Windows, run Python in UTF-8 mode (`set PYTHONUTF8=1` or
`python -X utf8 …`).

**D-Wave token.** Only the QA parts need a D-Wave Leap API token. The paper
experiments (`final_experiment`, `cycle_static_local`, `cycle_PoC`) read it
from the environment variable `DWAVE_API_TOKEN`; the tuning experiments and the
single-instance solvers also accept a local `.env` file (copy `.env.example`).
SA, the SAT solver, the dataset build and every analysis run without a token.
`--mock-qpu` replaces the QPU with a simulator for testing the pipeline.

## Quick start (no token)

```bash
python experiments/sat_solver/run.py data/6x6/normal/v4.py     # exact SAT reference
python experiments/sa_solver/run.py  data/6x6/normal/v4.py     # simulated annealing
python src/variables_theoretical.py                            # variable counts per encoding
```

## Reproducing the paper

Run the `sbatch` commands from `slurm/` after `mkdir -p logs` (the job logs and the
run lookup of the cycle and dataset jobs use `slurm/logs/`), e.g.
`cd slurm && mkdir -p logs && sbatch final_main.sbatch`; run the `python` commands
from the repository root.

| Step | Command | Needs |
|---|---|---|
| 1 Hyperparameters | `python experiments/run_all_tuning/run.py` | token (QA stages) |
| 2 Main experiment | `sbatch final_main.sbatch` | token, ~6 h on 12 cores |
| 3 CEGAR on failed runs (SA) | `sbatch cycle_static_local.sbatch --arms=sa_cell` (and `--arms=sa_edge`) | raw data of step 2 |
| 3b Same with the logarithmic cycle term | `sbatch cycle_static_log.sbatch --arms=sa_edge` (and `--arms=sa_cell`) | raw data of step 2 |
| 3c Same, each cycle in all colours (edge) | `sbatch cycle_static_log_allcolors.sbatch --arms=sa_edge` | raw data of step 2 |
| 4 Cycle proof of concept | `sbatch cycle_poc_full.sbatch` | token |
| 5 Joined dataset | `sbatch dataset.sbatch` | raw data of steps 2, 3, 3b and 3c |
| 6 Analysis, figures, tables | `python src/final_experiment/analyze.py results/final_experiment/<run> --qa-time=400`, then `python experiments/dataset/analysis.py [<dataset_dir>]`, `python experiments/dataset/paper_figures.py .` (paper figures and their statistics, `stats.json`/`stats.md`, to `results/final_dataset_analysis/paper_figures/`), `python experiments/dataset/scaling.py` (fits over grid size and hardness), `python experiments/dataset/chain_structure.py` (chain lengths of cell and edge variables) and `python experiments/cycle_PoC/analysis.py` | runs of step 2, dataset (step 5, or from Zenodo in `results/dataset/`, see below) |

The Slurm scripts were written for the LMU CIP pool cluster; each one calls the
corresponding `experiments/<name>/` script(s), which also run locally. The cycle
and dataset jobs end with a check against the raw data; the main run is checked
with `python experiments/final_experiment/tests/audit_run.py <run_dir>`. The pre-registered
statistics of the main run are computed by
`python src/final_experiment/analyze.py <run_dir>`; the paper compares the
solvers at 400 µs (`--qa-time=400`), and `analysis.py` checks its numbers against
that output.

**What reproduces exactly.** SA uses fixed seeds; with the pinned versions,
steps 2, 3, 3b and 3c give the same reads bit by bit (the SA arms of step 3 were
checked against an earlier run on every shared iteration). QA on real hardware
is stochastic: a rerun reproduces the results statistically, not read by read.
CEGAR on failed runs (step 3) is evaluated for SA only; the only QA run of it
used an earlier iteration rule and is not part of the dataset (see
[`experiments/cycle_static_local/README.md`](experiments/cycle_static_local/README.md)).

**Data.** The joined dataset (every read of every run with its bitstring, all
parameters, instances, embeddings and the original run records; ~590 MB,
Parquet) is not part of the repository because of its size and is available on
Zenodo, [doi:10.5281/zenodo.24539620](https://doi.org/10.5281/zenodo.24539620).
The dataset will be published on Zenodo upon acceptance of the paper.
Unzip `dataset.zip` in the repository root, which places it in
`results/dataset/`, to rerun the dataset analyses of step 6 (`analysis.py`,
`paper_figures.py`, `scaling.py`, `chain_structure.py`) without any QPU access;
without the run directory of step 2, `analysis.py` skips its cross-checks against it. The repository
contains the analysis output (`results/final_dataset_analysis/`), the tuning
results and the summaries of the cycle proof of concept.

---

## Method in brief

- **Cell encoding:** one binary variable per (cell, colour). Exactly one
  colour per cell and the same-colour degree (1 for terminals, 2 for path cells)
  are penalised; the cubic degree term is quadratised with a Rosenberg
  reduction (auxiliary variables, penalty `M`). Terminals are fixed.
- **Edge encoding:** one binary variable per (grid edge, colour); natively
  quadratic, no auxiliary variables. It is a relaxation (a path may touch
  itself), so every result is checked by the verifier.
- **Preprocessing:** three sound filters (terminal fixing, Manhattan distance,
  degree consistency) remove (cell, colour) pairs before the QUBO is built.
- **CEGAR:** the QUBO cannot forbid closed loops that are disconnected from the
  terminals. Ground-state reads are verified; genuine cycles are forbidden by a
  no-good term and the solver resamples. For solution quality, the cycles are
  taken from the lowest-energy reads of failed runs, at any energy. The no-good is a Rosenberg cascade
  (`r - 1` auxiliary variables for a cycle of `r` variables) or, in
  `cycle_static_log`, a term with `ceil(log2 r) - 1` auxiliary variables
  ([`src/qubo/cycle_log.py`](src/qubo/cycle_log.py)).
- **Verification:** coverage, terminals, degree and connectivity; only verified
  solutions count as solved.
- **Metrics:** success rate (Wilson 95 % CI), ground-state probability per read
  `p_gs`, `TTS99 = t_read · ln(0.01) / ln(1 − p_gs)`, ARPD, chain length,
  physical qubits; paired tests (Wilcoxon signed-rank, exact McNemar). The
  tables give uncorrected p-values and, for the pre-registered tests of the
  main run, also Holm-corrected ones.

The full specification of the main experiment is
[`experiments/final_experiment/METHODS.md`](experiments/final_experiment/METHODS.md).

## Repository structure

| Path | Contents |
|---|---|
| `data/` | Flow Free instances by grid size and category (see [`data/README.md`](data/README.md)) |
| `src/` | library code: QUBO encodings, CEGAR, solvers, preprocessing, experiment cores, dataset builder (see [`src/README.md`](src/README.md)) |
| `experiments/` | one folder per experiment or tool, each with a `README.md` (see [`experiments/README.md`](experiments/README.md)) |
| `slurm/` | job scripts for the cluster runs |
| `results/` | analysis output and tuning results (see [`results/README.md`](results/README.md)) |
| `lean/` | Lean 4 proof of the reduction from Zig-Zag Numberlink to Touchless Numberlink (NP-completeness, see [`lean/README.md`](lean/README.md)) |

## Tests

```bash
python experiments/dataset/tests/test_violations.py                   # violation definitions (3 tests need the raw run data)
python experiments/dataset/tests/test_build.py                        # dataset builder
python experiments/cycle_static_local/tests/test_core.py              # CEGAR vs. control core (both cycle terms)
python experiments/cycle_static_log/tests/test_log_term.py            # logarithmic cycle term, exhaustive
python experiments/final_experiment/tests/audit_run.py <run_dir>       # main run vs. raw SampleSets
python experiments/cycle_static_local/tests/check_run.py <run_dir>     # cycle run vs. raw SampleSets
python experiments/dataset/tests/check_dataset.py <dataset_dir>        # dataset vs. records and raw data
python experiments/dataset/tests/check_independent.py <dataset_dir>    # independent re-implementation of the violations
```

## License

MIT, see [`LICENSE`](LICENSE).
