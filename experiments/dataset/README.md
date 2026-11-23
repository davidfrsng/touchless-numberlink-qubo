# Joined dataset and analysis

`run.py` joins the main run (`final_experiment`) and the SA cycle runs
(`cycle_static_local`, `cycle_static_log`, `cycle_static_log_allcolors`) into one
dataset: every instance, run, iteration and **every single read
with its bitstring**, all parameters, embeddings and the original records. The
dataset ships with its own README and data dictionary (generated from
`src/dataset/schema.py` and `src/dataset/readme.py`). `analysis.py` computes
all figures and tables of the paper from it.

## Sources

| Run | Arms read | Variant (`cycle_variant`) | Name in the paper |
|---|---|---|---|
| `final_experiment/2026-10-18_17-59-00` | all 4, all annealing times | (one iteration per run) | main run |
| `cycle_static_local/2026-11-14_16-03-10_job228753` | SA cell | `cascade` | CEGAR-C |
| `cycle_static_local/2026-11-14_16-03-10_job228754` | SA edge | `cascade` | CEGAR-C |
| `cycle_static_log/2026-11-15_13-03-57_job228885` | SA cell | `log` | CEGAR-L |
| `cycle_static_log/2026-11-15_13-07-26_job228884` | SA edge | `log` | CEGAR-L |
| `cycle_static_log_allcolors/2026-11-15_17-46-32_job228942` | SA edge | `log_allcolors` | CEGAR-LA |

All cycle runs use the iteration rule `fixed`. Exactly one run per variant and
SA arm is read (`src/dataset/config.py`, `CYCLE_RUNS`); `primary` marks the
main variant of the paper (`cascade`, CEGAR-C); CEGAR-L and CEGAR-LA are its
supporting variants. The control branch is the same in all
variants (same failed runs, seeds and base QUBOs).
`fixed`: both branches always run iterations 2..10, a branch counts as solved
from its first solved iteration. `t_run` and the TTS99 of a branch count its
iterations up to its own first solution. The only QA cycle run used an earlier
rule (the control also stopped whenever CEGAR stopped) and is not included; no
QPU time was left for a rerun.

## Tables (Parquet)

| Table | One row = | Key |
|---|---|---|
| `instances` | instance: features, endpoints, solution, source code | `instance` |
| `instance_arm` | instance × arm × annealing time: parameters, QUBO, solution bitstring, embedding, main-run metrics | `instance, arm, annealing_time_us` |
| `runs` | run of the main experiment | `run_uid` |
| `cycle_runs` | failed run in a cycle run: trigger, CEGAR branch, control branch | `run_uid, cycle_run` |
| `iterations` | one sample call | `iteration_uid` |
| `cycle_instance_arm` | instance × arm × cycle run: CEGAR vs. control | `instance, arm, annealing_time_us, cycle_run` |
| `reads` | one read: energies, violations | `iteration_uid, read` |
| `reads_samples` | bitstring of a read (`np.packbits`) | `iteration_uid, read` |
| `sample_variables` | variable order of the bitstrings of an iteration | `iteration_uid` |
| `embeddings` | QA embedding (base and re-embeddings) | `embedding_sha256` |

Plus `csv/` (small tables), `meta/` (all files of the run directories except
`raw/`, the experiment READMEs, the code of the definitions), `README.md` and
`dataset_manifest.json` (rows, columns, SHA-256 of every file, code version).

The violations of a read are computed by `src/qubo/violations.py` on the
decoded board, identically for both encodings and following the formal rules:
coverage (empty and multi-coloured cells, counted for each of their colours),
same-colour degree (a path must not touch itself), genuine cycles (closed rings
without a terminal) and disconnected cells; terminals are never counted as
violated, but their degree is checked. For the edge encoding the edge view
(`edge_degree`, `edge_cycles`) is stored in addition.

## Running

```bash
# on the cluster, where the raw data lives (about 30 min including the check)
cd slurm && sbatch dataset.sbatch                       # -> results/dataset
# small local test build
python experiments/dataset/run.py --test --instances=5x7_normal_v5 \
       --cycle_runs=2026-11-14_16-03-10_job228753,2026-11-14_16-03-10_job228754
# the analysis needs the annealing time of the pre-registered analysis of the main run
python src/final_experiment/analyze.py results/final_experiment/2026-10-18_17-59-00 --qa-time=400

# analysis of the paper -> results/final_dataset_analysis/
python experiments/dataset/analysis.py [<dataset_dir>]
```

The build aborts (exit 3) if a record field has no column in the schema or if
records and raw data disagree (number of reads, energy statistics, `E_best`,
reads at `E_min`, solved, chain breaks, beta range, base energies, embedding
hashes, `E_min`, instance hashes). It writes to `<out>.partial` and renames at
the end.

`analysis.py` (with `analysis_rq.py`) writes the RQ1–RQ3 figures and tables,
the preprocessing and annealing-time analysis, CEGAR vs. control (one folder
per variant, plus `cegar_variants/` with all variants in one plot) and the
limits table, and checks every number against an independent source: the
original records, the pre-registered analysis (`src/final_experiment/analyze.py`)
and a recomputation from the raw bitstrings (`report.md`, section of checks).

## Tests

- `tests/test_violations.py`: violation definitions on hand-built boards and
  real reads.
- `tests/test_build.py`: schema check, record vs. raw data (every manipulated
  metric is detected), small build, and every corruption injected into a built
  dataset is found by `check_dataset.py`.
- `tests/check_dataset.py <dir> [--all_raw]`: checks a built dataset
  independently of the build code (files and hashes, keys and references,
  completeness against the records, every row against the raw data including a
  rebuilt CEGAR QUBO, all derived columns and aggregates); runs at the end of
  the Slurm job.
- `tests/check_independent.py <dir>`: independent re-implementation of the
  read violations (networkx) compared on a stratified sample.
