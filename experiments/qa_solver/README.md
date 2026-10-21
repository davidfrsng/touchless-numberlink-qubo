# QA solver

Quantum annealing on D-Wave `Advantage2_system1` for one instance: preprocessing,
QUBO, embedding (best of several minorminer seeds), sampling with CEGAR,
unembedding, verification. Needs a D-Wave token (`DWAVE_API_TOKEN` or `.env`).

## Usage

```bash
python experiments/qa_solver/run.py <instance_path|WxH> [--qubo=cell|edge] [--KEY=VALUE ...]

python experiments/qa_solver/run.py data/5x5/normal/v1.py --qubo=cell
python experiments/qa_solver/run.py 6x6 --num_runs=20 --annealing_time_us=100 --pause=false
```

Default encoding: edge.

## Default profile (tuned)

| | runs | reads | A / B / M | chain strength | schedule |
|---|---|---|---|---|---|
| cell | 10 | 285 | 2 / 1 / 4 | `uniform_torque_compensation`, prefactor 1.2 | pause at s = 0.3 for 100 µs |
| edge | 10 | 250 | 1 / 1 / — | prefactor 1.6 | pause at s = 0.4 for 200 µs |

Further options: `--cycles=none|penalty|classical`, `--cycle_max_iter`,
`--cycle_penalty`, `--annealing_time_us` (with `--pause=false`),
`--anneal_s`, `--pause_us`, `--reverse=true` (reverse annealing seeded by SA),
`--num_spin_reversal_transforms`, `--embedding_seeds`, `--emb_tries`,
`--run_spacing_s`, `--no-filter`.

The final experiment does **not** use this script: it runs forward annealing
at five fixed annealing times (see `experiments/final_experiment/METHODS.md`).

## Output

`results/qa_solver/<size>/<instance>/<encoding>/<timestamp>/`: `summary.json`,
`analysis.json` (energies, success rate, chain quality, violations) and a figure
of the best sample; consumed QPU time is added to `results/qpu_budget.json`.
