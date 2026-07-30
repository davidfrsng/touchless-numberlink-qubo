# Flow-Free QUBO — Demonstrator (Proof of Concept)

A small script that solves **one** Flow-Free instance with all three solvers of
the thesis and compares their solutions:

1. **SAT** — `solve_sat` (Glucose3 + CEGAR), the exact reference — 1 run
2. **SA**  — `solve_run_cegar_sa` (Simulated Annealing + CEGAR) — 10 runs
3. **QA**  — `solve_run_penalty_resilient` (Quantum Annealing, D-Wave QPU) — 10 runs

All three run under the **tuned parameters** from the thesis and use the same
QUBO, preprocessing filter and CEGAR cycle handling. The one deviation is the
annealing time of the edge encoding: 400 µs as in the limitations experiment of
the thesis, instead of the 200 µs of the tuning table. **No logic is
re-implemented** — the script only orchestrates the project's own modules in
`../src` (exactly the code used for the experiments). Note that energies are
specific to the penalty weights, so they differ from the proof-of-concept
chapter of the thesis.

## Requirements

Python 3.10+. The dependencies are listed in `requirements.txt` (they are already
part of the main thesis environment):

```bash
pip install -r requirements.txt
```

## Run it

From this folder (`flowfree-qubo/Demonstrator/`):

```bash
python run.py                    # 4x4 instance, cell encoding (defaults)
python run.py --instance 7x7     # choose the instance: 4x4 | 5x5 | 7x7
python run.py --encoding edge    # choose the encoding: cell | edge
python run.py --cegar            # enable cycle handling (off by default)
```

The experiment always runs on **one** selected instance (default `4x4`). `5x5`
and `7x7` are taken from the Flow Free game; the `4x4` baseline is hand-built,
like the `6x5` below.

## D-Wave token (for the quantum annealer)

The token is read from **`flowfree-qubo/.env`** (one level up), key:

```
DWAVE_API_TOKEN=your-token-here
```

- **With** a valid token, QA runs live on the QPU (`Advantage2_system1`).
- **Without** a token, the demonstrator still runs **SAT and SA**; the QA panel
  is shown as *skipped*. So it works out of the box even without QPU access.

## Optional: the `6x5` instance

> **Not from the Flow Free game.** Hand-built, not part of the benchmark of the
> thesis. It exists only to show that CEGAR works.

```bash
python run.py --instance 6x5 --encoding cell --cegar
```

Quantum annealing does not solve it either way; its embedding is beyond the
chain-length limit reported in the thesis.

## Output

Each run writes to `results/<timestamp>/`:

- `sat_summary.json`, `sa_summary.json`, `qa_summary.json` — one summary per
  solver (instance, QUBO, preprocessing, theoretical minimum energy, per-run
  results, best solution). Without a token the QA file is still written and
  records why the solver was skipped.
- `demonstrator_<instance>_<encoding>.png` — one figure with three panels
  (SAT | SA | QA), each showing the solved board plus its best / minimum energy.
