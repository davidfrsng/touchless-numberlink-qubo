# SA solver

Simulated annealing (`dwave-samplers.SimulatedAnnealingSampler`, CPU) on one
instance, with the same preprocessing, QUBO builder, CEGAR loop and verifier as
the QA solver.

## Usage

```bash
python experiments/sa_solver/run.py <instance_path|WxH> [--qubo=cell|edge] [--KEY=VALUE ...]

python experiments/sa_solver/run.py data/6x6/normal/v4.py
python experiments/sa_solver/run.py 7x7 --qubo=cell --num_sweeps=32000
python experiments/sa_solver/run.py data/5x5/normal/v1.py --num_runs=20 --seed_base=100 --no-filter
```

Default encoding: edge. `WxH` expands to a default instance of that size.

## Default profile (tuned)

| | runs | reads | sweeps | A / B / M | seed base |
|---|---|---|---|---|---|
| cell | 10 | 125 | 16000 | 2 / 1 / 4 | 42 |
| edge | 10 | 125 | 16000 | 1 / 1 / — | 20 |

Every field can be overridden with `--KEY=VALUE` (`num_runs`, `num_reads`,
`num_sweeps`, `A`, `B`, `M`, `seed_base`, `cycles=none|penalty`,
`cycle_max_iter`, `cycle_penalty`); `--no-filter` disables preprocessing.

## Output

`results/sa_solver/<size>/<instance>/<encoding>/<timestamp>/`: `summary.json` (all
parameters and per-run details), `analysis.json` (energies, success rate,
TTS99, violations) and a figure of the best sample.
