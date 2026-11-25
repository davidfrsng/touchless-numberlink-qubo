# results/

Only the results that the paper reports are versioned here. Experiment runs
write to `results/<experiment>/<timestamp>/`; the large runs (`final_experiment`,
`cycle_static_local`, `cycle_static_log`, `cycle_static_log_allcolors`) and the joined dataset (`results/dataset/`, ~590 MB) are
distributed separately (see the top-level [`README.md`](../README.md)).

| Folder | Contents | Produced by |
|---|---|---|
| `final_dataset_analysis/` | all figures and tables of the paper (see below) | `experiments/dataset/analysis.py`, `experiments/dataset/paper_figures.py`, `experiments/cycle_PoC/analysis.py` |
| `cycle_PoC/6x5/v1/` | `summary.json` of the eight final runs of the cycle proof of concept (CEGAR vs. control and base vs. cycle-term QUBO; SA and QA; cell and edge) | `slurm/cycle_poc_full.sbatch` |
| `penalty_tuning_{cell,edge}/` | grid of penalty weights and the selected `best_penalty.json` | `experiments/penalty_tuning_*` |
| `sa_tuning_{cell,edge}/` | reads × sweeps tuning, train/test generalisation | `experiments/sa_tuning_*` |
| `qa_tuning_{cell,edge}/` | chain strength and annealing time × reads tuning; two runs each (the TTS comparison and the chain-strength sweep come from different runs) | `experiments/qa_tuning_*` |
| `variables_theoretical/` | variable counts per colour of both encodings | `src/variables_theoretical.py` |
| `pipeline_figure/` | solving pipeline figure | — |
| `cegar_landscape/<timestamp>/` | energy landscape of the CEGAR QUBOs (check of Sec. 6.5, not reported in the paper) | `experiments/cegar_landscape/run.py`, `slurm/cegar_landscape.sbatch` |
| `embedding_chains/<timestamp>/` | check of the chain-length statement of Sec. 6.3 (cell vs. edge embeddings, not reported in the paper) | `experiments/embedding_chains/run.py`, `slurm/embedding_chains.sbatch` |

## `final_dataset_analysis/`

| Folder | Contents |
|---|---|
| `RQ1/` | cell vs. edge under SA and QA: success rate, TTS99, max chain length, physical qubits; tables with paired tests (`tabellen/`, Markdown, CSV, LaTeX), and the same tests without the five tuning instances (`tabellen/rq1_{SA,QA}_without_training.*`); success rate and TTS99 over the free cells `F` with a linear (`free_cell/`) and a logarithmic x-axis (`free_cell_log/`) |
| `embedding_chains/` | `chain_structure.md`: why the edge encoding has a longer mean but a shorter maximum chain than the cell encoding (`experiments/dataset/chain_structure.py`) |
| `RQ2/` | SA vs. QA per encoding: success rate per instance and vs. max chain length; tables |
| `limitations/` | limits of QA: success rate and TTS99 vs. max chain length, number of variables, grid size `N` and hardness `L`; predictor table and limits table |
| `preprocessing/` | QUBO variables before and after preprocessing |
| `annealing_experiment/` | QA: success rate, TTS99 and violations vs. the five annealing times |
| `cegar_vs_control/` | CEGAR (cascade term, as in the paper) vs. matched control on failed SA runs, per encoding: cycles, success rate, ARPD, TTS99, success rate and cycles over the iterations, and over the iterations: violations of the best read (`7`: degree, coverage, cycles), distinct cycles found in all lowest-energy reads and added to the QUBO (`8`), QUBO size relative to the base QUBO (`9`), ARPD of the best read (`10`), SA CPU time per iteration (`11`) and, for edge, cycles of the best read in the edge view, as CEGAR detects them, next to the board view (`12`) |
| `cegar_log_vs_control/` | the same for CEGAR with the logarithmic cycle term (`cycle_static_log`), both encodings |
| `cegar_log_allcolors_vs_control/` | the same for CEGAR with the logarithmic term, every cycle forbidden in all colours (`cycle_static_log_allcolors`), edge only |
| `cegar_variants/<arm>/` | plots 1–13 of `cegar_vs_control/` with the control and all CEGAR variants in one plot (7: three panels; 11 and 13: each variant with the control of its own run, since run times differ between runs), plus `14_zyklen_ungeloeste_runs_vs_iteration.png`: cycles in the lowest-energy read of each iteration, unsolved runs only |
| `scaling/` | success rate (logistic fit, x50), ARPD (LOWESS) and TTS99 (log-linear) vs. grid size `N` and hardness `L` for SA and QA, both encodings, with 95% bootstrap bands; fit table in `tabellen/` (`experiments/dataset/scaling.py`) |
| `paper_figures/` | the data figures of the paper as PNG (TTS99 and success rate over the free cells `F = mn − 2k`; CEGAR success rate and cycles over the iterations, with the shared legend) and their statistics in `stats.json` and `stats.md` (per figure and series: n, Spearman rho and p, fit parameters, axis ranges; SAT success rate); written by `experiments/dataset/paper_figures.py` from the dataset in `results/dataset/`. The other figures of the paper are not produced by the code in this repository: `pipeline.pdf` is a PowerPoint slide; `constraints_stages_{cell,edge}.pdf` and `6x6_instance{,_solved}.png` were made with Matplotlib, but no script for them is versioned |
| `plots_staged/` | CEGAR vs. control plots that were taken out of the paper (cactus plots of SA cell, cycles over the iterations); written by `experiments/dataset/paper_figures.py` |
| `cycle_6x5_PoC/` | proof figure (ground states of the cycle instance), per-batch and per-run results, tables |
| `report.md`, `results.json` | all numbers and tests, and the list of cross-checks against the original records and raw data |

File and folder names in this analysis are German (`erfolgsrate` = success
rate, `zyklen` = cycles, `verletzungen` = violations, `tabellen` = tables,
`beweis` = proof, `ohne`/`mit` = without/with).
