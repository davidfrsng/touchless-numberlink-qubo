# Final experiment (RQ1–RQ3)

One consistent run of **{cell, edge} × {SA, QA}** on the same 103 game
instances, with the same QUBOs, embeddings and verifier; QA additionally at
**five annealing times** (20, 50, 100, 200, 400 µs). The complete
specification — benchmark, parameters, run semantics, records and the
pre-registered analysis — is in [`METHODS.md`](METHODS.md).

## Parameters

| | cell | edge |
|---|---|---|
| penalties | A = 2, B = 1, M = 4 | A = 1, B = 1 |
| cycle term | P = A, cascade M_ros = 2P | P = A, cascade M_ros = 2P |
| chain strength | `uniform_torque_compensation` on the spin form, prefactor 1.2 | prefactor 1.6 |
| QA | `Advantage2_system1`, 1000 reads per call, 20/50/100/200/400 µs, forward annealing, majority vote | same |
| SA | 100 reads × 32000 sweeps, default beta schedule | same |
| runs | 10 per (instance, arm), for QA per annealing time | same |
| CEGAR | at most 5 iterations, cycle terms only for reads at `E_min` | same |
| embedding | minorminer, seeds 0–4, best by max chain → spread → qubits, one per (instance, encoding) | same |
| SA seed | `42 + r + 1000·(iteration − 1)` | same |

Preflight result: on all 103 instances, both QUBOs have exactly one ground
state, the solution. CEGAR stays active as a safety net but cannot trigger;
cycles are studied in [`../cycle_PoC`](../cycle_PoC) and
[`../cycle_static_local`](../cycle_static_local).

## Running

```bash
# on the cluster (token in ~/.dwave_token, exported to DWAVE_API_TOKEN by the job script)
cd slurm && mkdir -p logs
sbatch final_main.sbatch                          # all phases
sbatch final_main.sbatch --resume=<timestamp>     # continue after an interruption

# locally
python experiments/final_experiment/run.py --phase=all
python experiments/final_experiment/run.py --smoke --phase=all              # 5 instances, 1 run per arm
python experiments/final_experiment/run.py --smoke --phase=all --mock-qpu   # no token, no QPU
```

Phases: `env`, `dataset`, `preflight`, `embed`, `estimate`, `sa`, `qa`,
`finalize` (select one with `--phase=`). QPU time is booked in
`results/qpu_budget_paper.json`; `estimate` aborts if 1.5 × the estimate
exceeds the remaining budget. Exit codes: 0 ok, 2 code error, 3 data error,
4 budget, 130 interrupted. The reported run took about 6 h on 12 cores.

## Output

`results/final_experiment/<timestamp>/` — see [`METHODS.md`](METHODS.md),
Section 12: `config.json`, `environment.json`, `manifest.json`,
`preflight.json`, `hardware_graph.json`, `embedding_stats.jsonl`,
`budget_estimate.json`, `runs_<arm>.jsonl` (one record per run with every
iteration), `summary.json.gz`, `log.txt`, and the raw data `raw/`
(every SampleSet), `qubos/`, `embeddings/`.

The reported run is `2026-10-18_17-59-00`; all its files except `raw/` are
part of the joined dataset (`meta/final_experiment/`).

## Analysis and checks

```bash
python src/final_experiment/analyze.py <run_dir>             # pre-registered analysis -> <run_dir>/analysis/
python experiments/final_experiment/tests/audit_run.py <run_dir>
```

`audit_run.py` recomputes every stored iteration-1 metric from the raw
SampleSets (energies, reads at `E_min`, valid reads, seeds, chain strength,
annealing time) and checks completeness. The figures and tables of the paper
are produced from the joined dataset by
[`../dataset/analysis.py`](../dataset).
