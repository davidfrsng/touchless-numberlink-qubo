# Paper figures: statistics

Written by `experiments/dataset/paper_figures.py` from the final dataset in `results/dataset/` (doi:10.5281/zenodo.24539620); all values in full precision in `stats.json`.
Spearman rho and p over all instances of a series; fits over all instances; bands: 95 % bootstrap over the instances (1000 resamples, seed 11).
SAT (dashed line in `limits_success_free_*`): 103/103 instances solved, success rate 1.0.

## Paper figures (this folder)

### `rq1_tts_free_sa.png`

TTS99 [s] of the solved instances over the free cells F = mn - 2k, SA (CPU time); fit: log10(TTS99) = intercept + slope * F.

Folder `results/final_dataset_analysis/paper_figures`; x [13.5, 49.5], y [0.01, 1e+04] (log).

| Series | n | Spearman rho | p | p < 0.05 | Fit | Parameters |
|---|---|---|---|---|---|---|
| Cell | 58 | 0.7863 | 2.59e-13 | yes | log-linear | intercept = -3.137, slope = 0.1725 |
| Edge | 94 | 0.8655 | 2.26e-29 | yes | log-linear | intercept = -3.574, slope = 0.1408 |

### `rq1_tts_free_qa.png`

TTS99 [s] of the solved instances over the free cells F = mn - 2k, QA at 400 us (QPU time); fit: log10(TTS99) = intercept + slope * F.

Folder `results/final_dataset_analysis/paper_figures`; x [13.5, 36.5], y [0.0001, 100] (log).

| Series | n | Spearman rho | p | p < 0.05 | Fit | Parameters |
|---|---|---|---|---|---|---|
| Cell | 19 | 0.4042 | 0.0861 | no | log-linear | intercept = -3.158, slope = 0.1238 |
| Edge | 26 | 0.4061 | 0.0395 | yes | log-linear | intercept = -2.568, slope = 0.06311 |

### `rq3_cegar_success_iter.png`

Folder `results/final_dataset_analysis/paper_figures`; x [0.7, 10.3], y [0, 0.5] (linear).

| Curve |
|---|
| Control |
| CEGAR-C |
| CEGAR-L |

### `rq3_cegar_success_iter_edge.png`

Folder `results/final_dataset_analysis/paper_figures`; x [0.7, 10.3], y [0, 0.8] (linear).

| Curve |
|---|
| Control |
| CEGAR-C |
| CEGAR-L |
| CEGAR-LA |

### `rq3_cycles_unsolved.png`

Folder `results/final_dataset_analysis/paper_figures`; x [0.7, 10.3], y [0, 2.958] (linear).

| Curve |
|---|
| Control |
| CEGAR-C |
| CEGAR-L |

### `rq3_cycles_unsolved_edge.png`

Folder `results/final_dataset_analysis/paper_figures`; x [0.7, 10.3], y [0, 2.958] (linear).

| Curve |
|---|
| Control |
| CEGAR-C |
| CEGAR-L |
| CEGAR-LA |

### `rq3_legend.png`

Folder `results/final_dataset_analysis/paper_figures`.

| Legend entry |
|---|
| Control |
| CEGAR-C |
| CEGAR-L |
| CEGAR-LA |

### `limits_success_free_cell.png`

Success rate over the free cells F = mn - 2k, cell encoding, SA vs QA at 400 us (not embeddable = unsolved); fit: success = 1 / (1 + exp(-(intercept + slope * F))) over the runs; dashed line: SAT success rate.

Folder `results/final_dataset_analysis/paper_figures`; x [13, 70], y [-0.03, 1.03] (linear).

| Series | n | Spearman rho | p | p < 0.05 | Fit | Parameters |
|---|---|---|---|---|---|---|
| SA | 103 | -0.8454 | 2.88e-29 | yes | logistic | intercept = 9.484, slope = -0.3528, x50 = 26.88, McFadden R2 = 0.536 |
| QA | 103 | -0.5803 | 1.32e-10 | yes | logistic | intercept = 5.913, slope = -0.3324, x50 = 17.79, McFadden R2 = 0.428 |

### `limits_success_free_edge.png`

Success rate over the free cells F = mn - 2k, edge encoding, SA vs QA at 400 us (not embeddable = unsolved); fit: success = 1 / (1 + exp(-(intercept + slope * F))) over the runs; dashed line: SAT success rate.

Folder `results/final_dataset_analysis/paper_figures`; x [13, 70], y [-0.03, 1.03] (linear).

| Series | n | Spearman rho | p | p < 0.05 | Fit | Parameters |
|---|---|---|---|---|---|---|
| SA | 103 | -0.7169 | 1.65e-17 | yes | logistic | intercept = 9.327, slope = -0.2289, x50 = 40.75, McFadden R2 = 0.479 |
| QA | 103 | -0.6517 | 8.98e-14 | yes | logistic | intercept = 6.59, slope = -0.3239, x50 = 20.35, McFadden R2 = 0.454 |

## Staged plots (not in the paper)

### `rq3_cegar_cycles.png`

Folder `results/final_dataset_analysis/plots_staged`; x [0.5, 69.5], y [0, 8.61] (linear).

| Curve |
|---|
| CEGAR |
| Control |

### `rq3_cegar_success.png`

Folder `results/final_dataset_analysis/plots_staged`; x [0.5, 69.5], y [0, 1.05] (linear).

| Curve |
|---|
| CEGAR |
| Control |

### `rq3_cegar_arpd.png`

Folder `results/final_dataset_analysis/plots_staged`; x [0.5, 69.5], y [0, 8.085] (linear).

| Curve |
|---|
| CEGAR |
| Control |

### `rq3_cegar_tts.png`

Folder `results/final_dataset_analysis/plots_staged`; x [0.5, 46.5], y [10, 1e+05] (log).

| Curve |
|---|
| CEGAR (46) |
| Control (37) |

### `rq3_cegar_cycles_iter.png`

Folder `results/final_dataset_analysis/plots_staged`; x [0.7, 10.3], y [1, 2.269] (linear).

| Curve |
|---|
| CEGAR |
| Control |

## Values in the running text of the paper

SAT run time per instance: mean 0.216 ms, median 0.166 ms.

Instances solved by QA but not by SA: cell 0, edge 0.

| Arm | solved instances | largest solved grid (instance) | largest solved F | largest solved QUBO (variables) | largest embeddable grid |
|---|---|---|---|---|---|
| qa_cell | 19 | 6x6 (6x6_normal_v6) | 24 | 174 | 9x9 |
| qa_edge | 26 | 7x7 (7x7_normal_v1) | 35 | 107 | 9x9 |
| sa_cell | 58 | 7x7 (7x7_normal_v8) | 35 | 529 | – |
| sa_edge | 94 | 8x8 (8x8_normal_v9) | 48 | 538 | – |
