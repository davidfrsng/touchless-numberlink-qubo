# SAT / SA / QA cell baseline

Proof-of-concept baseline: **one** 4x4 instance is solved with the untuned
baseline model (cell encoding, A = 1, B = 1, M = 5) by SAT (1 run), SA (3 runs)
and QA (3 runs, QPU) — the same QUBO and the same preprocessing for all three
solvers.

## Usage

```bash
python experiments/sat_sa_qa_cell_baseline/run.py [--KEY=VALUE ...]
```

Output: `results/sat_sa_qa_cell_baseline/<timestamp>/` (`summary.json` and
`baseline_4x4.png` with one panel per solver, drawn by
`src/sat_sa_qa_cell_baseline/visualize.py`).
