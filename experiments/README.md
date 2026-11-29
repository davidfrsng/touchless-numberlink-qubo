# experiments/ — experiments and tools

One folder per experiment or tool, each with a `README.md` and a `run.py`.
Results are written to `results/<name>/<timestamp>/`.

## Paper experiments

| Folder | Purpose | QPU |
|---|---|---|
| [`final_experiment`](final_experiment) | RQ1–RQ3: {cell, edge} × {SA, QA} on 103 instances, QA at five annealing times | yes |
| [`cycle_static_local`](cycle_static_local) | CEGAR on the lowest-energy reads of failed runs vs. a matched control | yes |
| [`cycle_static_log`](cycle_static_log) | the same with the logarithmic cycle term (fewer auxiliary variables) | yes |
| [`cycle_static_log_allcolors`](cycle_static_log_allcolors) | the same, each detected cycle forbidden in all colours (edge encoding, test) | yes |
| [`cycle_PoC`](cycle_PoC) | cycle proof of concept on an instance whose ground state contains a cycle | yes |
| [`dataset`](dataset) | joined dataset of `final_experiment` and the CEGAR runs (`cycle_static_local`, `cycle_static_log`, `cycle_static_log_allcolors`), and the analysis of the paper | no |
| [`cegar_landscape`](cegar_landscape) | energy landscape of the rebuilt CEGAR QUBOs: lifted trap, funnel and ruggedness vs. the base QUBO (check of Sec. 6.5, not reported in the paper) | no |
| [`embedding_chains`](embedding_chains) | check of the chain-length statement of Sec. 6.3 on the original and on new embeddings (not reported in the paper) | no |

## Hyperparameter tuning

| Folder | Purpose | QPU |
|---|---|---|
| [`penalty_tuning_cell`](penalty_tuning_cell), [`penalty_tuning_edge`](penalty_tuning_edge) | grid search of the penalty weights with SA | no |
| [`sa_tuning_cell`](sa_tuning_cell), [`sa_tuning_edge`](sa_tuning_edge) | reads × sweeps split at fixed compute | no |
| [`qa_tuning_cell`](qa_tuning_cell), [`qa_tuning_edge`](qa_tuning_edge) | chain strength and annealing time × reads | yes |
| [`run_all_tuning`](run_all_tuning) | runs the whole chain (penalty → SA → QA) | yes |

## Solvers and tools

| Folder | Purpose | QPU |
|---|---|---|
| [`sat_solver`](sat_solver) | exact SAT reference solution of one instance | no |
| [`sa_solver`](sa_solver) | simulated annealing on one instance | no |
| [`qa_solver`](qa_solver) | quantum annealing on one instance | yes |
| [`sat_sa_qa_cell_baseline`](sat_sa_qa_cell_baseline) | all three solvers on one 4x4 instance (baseline) | yes |
| [`solution_verifier`](solution_verifier) | checks a solution against the Flow Free rules | no |
| [`instance_audit_cell`](instance_audit_cell), [`instance_audit_edge`](instance_audit_edge) | encoding-specific hardness audit per instance | no |
| [`instance_creator`](instance_creator) | interactive editor for new instances | no |

QPU experiments need a D-Wave token (see the top-level [`README.md`](../README.md)).
