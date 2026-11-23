# src/ — library code

Shared logic imported by the experiments in `experiments/`.

## Core

| Path | Contents |
|---|---|
| `qubo/` | `qubo_cell.py` (cell encoding), `qubo_edge.py` (edge encoding), `__init__.py` (encoding dispatcher: `build_qubo`, `reconstruct`, `theoretical_min_energy`, `add_cycle_penalty`), `cegar.py` (cycle no-goods, Rosenberg cascade), `cycles.py` (genuine cycle detection), `ground_state.py` (SAT-based `E_min`), `violations.py` (per-read violations used by the dataset) |
| `sat/` | `sat_solver.py` (Glucose3 + CEGAR reference solver), `ground_states.py` (SAT enumeration of all QUBO ground states) |
| `sa/` | simulated annealing (`sa_solver_easy.py`), CEGAR loop of the single-instance and tuning experiments (`cegar_sa.py`), instance loading and verification helpers (`sa_solver.py`) |
| `qa/` | D-Wave sampling and embedding (`sampling.py`), analysis of single QA runs (`analyze.py`) |
| `heuristics/` | the three preprocessing filters |

## Experiments

| Path | Contents |
|---|---|
| `final_experiment/` | main experiment: configuration, benchmark manifest, preflight gates, embedding, QPU estimate and budget, run semantics, I/O, pre-registered analysis (`analyze.py`) |
| `cycle_static_local/` | CEGAR on the lowest-energy reads of failed runs vs. a matched control (both cycle terms; `experiments/cycle_static_log` uses the logarithmic one) |
| `dataset/` | builder of the joined dataset: configuration, Parquet schema with data dictionary, records, reads, generated README |
| `instance_audit/` | encoding-specific hardness audit per instance |
| `instance_creator/` | interactive instance editor |
| `qa_tuning_cell/`, `qa_tuning_edge/` | drivers of the QA tuning stages |
| `sat_sa_qa_cell_baseline/` | figures of the baseline experiment |

## Utilities

| File | Contents |
|---|---|
| `benchmark_stats.py` | quantiles, confidence intervals, TTS99, violation categories |
| `experiment_utils.py` | CLI parsing and helpers of the single-instance experiments |
| `qpu_budget.py` | QPU time tracker of the tuning experiments |
| `theme.py`, `visualize.py` | plot theme and board rendering |
| `variables_theoretical.py` | variable counts per colour of both encodings (paper figure) |
| `visualize_multi.py` | figure of instances with multiple solutions |
| `penalty_tuning_heatmap.py`, `penalty_heatmap_cell_AB.py`, `sa_tuning_plot.py`, `qa_tuning_plot.py`, `cs_prefactor_plot.py` | figures of the tuning experiments (read only `summary.json`, no QPU) |

Experiment scripts add `src/`, `src/sa`, `src/sat`, `src/qa`, `src/heuristics`
and `experiments/solution_verifier` to `sys.path`; modules import each other by
these flat names.
