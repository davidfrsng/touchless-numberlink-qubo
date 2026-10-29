# results/

Only the results that the paper reports are versioned here. Experiment runs
write to `results/<experiment>/<timestamp>/`; the large runs (`final_experiment`,
`cycle_static_local`) and the joined dataset (`results/dataset/`, ~400 MB) are
distributed separately (see the top-level [`README.md`](../README.md)).

| Folder | Contents | Produced by |
|---|---|---|
| `final_dataset_analysis/` | all figures and tables of the paper (see below) | `experiments/dataset/analysis.py`, `experiments/cycle_PoC/analysis.py` |
| `cycle_PoC/6x5/v1/` | `summary.json` of the eight final runs of the cycle proof of concept (CEGAR vs. control and base vs. cycle-term QUBO; SA and QA; cell and edge) | `slurm/cycle_poc_full.sbatch` |
| `penalty_tuning_{cell,edge}/` | grid of penalty weights and the selected `best_penalty.json` | `experiments/penalty_tuning_*` |
| `sa_tuning_{cell,edge}/` | reads × sweeps tuning, train/test generalisation | `experiments/sa_tuning_*` |
| `qa_tuning_{cell,edge}/` | chain strength and annealing time × reads tuning; two runs each (the TTS comparison and the chain-strength sweep come from different runs) | `experiments/qa_tuning_*` |
| `variables_theoretical/` | variable counts per colour of both encodings | `src/variables_theoretical.py` |
| `pipeline_figure/` | solving pipeline figure | — |

## `final_dataset_analysis/`

| Folder | Contents |
|---|---|
| `RQ1/` | cell vs. edge under SA and QA: success rate, TTS99, max chain length, physical qubits; tables with paired tests (`tabellen/`, Markdown, CSV, LaTeX) |
| `RQ2/` | SA vs. QA per encoding: success rate per instance and vs. max chain length; tables |
| `limitations/` | limits of QA: success rate and TTS99 vs. max chain length, number of variables, grid size `N` and hardness `L`; predictor table and limits table |
| `preprocessing/` | QUBO variables before and after preprocessing |
| `annealing_experiment/` | success rate, TTS99 and violations vs. the five annealing times, without and with CEGAR |
| `cegar_vs_control/` | CEGAR vs. matched control on failed runs per arm: cycles, success rate, ARPD, TTS99, and success rate and cycles over the iterations |
| `scaling/` | success rate (logistic fit, x50), ARPD (LOWESS) and TTS99 (log-linear) vs. grid size `N` and hardness `L` for SA and QA, both encodings, with 95% bootstrap bands; fit table in `tabellen/` (`experiments/dataset/scaling.py`) |
| `plots_staged/` | CEGAR vs. control plots that were taken out of the paper (cactus plots of SA cell, cycles over the iterations); written by `experiments/dataset/paper_figures.py` |
| `cycle_6x5_PoC/` | proof figure (ground states of the cycle instance), per-batch and per-run results, tables |
| `report.md`, `results.json` | all numbers and tests, and the list of cross-checks against the original records and raw data |

File and folder names in this analysis are German (`erfolgsrate` = success
rate, `zyklen` = cycles, `verletzungen` = violations, `tabellen` = tables,
`beweis` = proof, `ohne`/`mit` = without/with).
