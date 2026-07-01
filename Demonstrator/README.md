# Flow-Free QUBO — Demonstrator (Proof of Concept)

A small script that solves **one** Flow-Free instance with all three solvers of
the thesis and shows that they reach the same solution:

1. **SAT** — `solve_sat` (Glucose3 + CEGAR), the exact reference — 1 run
2. **SA**  — `solve_run_cegar_sa` (Simulated Annealing + CEGAR) — 10 runs
3. **QA**  — `solve_run_penalty` (Quantum Annealing + CEGAR, D-Wave QPU) — 10 runs

All three run under the **tuned parameters** from the thesis and use the same
QUBO, preprocessing filter and CEGAR cycle handling. **No logic is
re-implemented** — the script only orchestrates the project's own modules in
`../../src` (exactly the code used for the experiments).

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
```

The experiment always runs on **one** selected instance (default `4x4`).

## D-Wave token (for the quantum annealer)

The token is read from **`flowfree-qubo/.env`** (one level up), key:

```
DWAVE_API_TOKEN=your-token-here
```

- **With** a valid token, QA runs live on the QPU (`Advantage2_system1`).
- **Without** a token, the demonstrator still runs **SAT and SA**; the QA panel
  is shown as *skipped*. So it works out of the box even without QPU access.
- Larger instances / the edge encoding may not embed on the QPU; QA then reports
  *unavailable* — this is exactly the embedding limit discussed in the thesis.

## Output

Each run writes to `results/<timestamp>/`:

- `sat_summary.json`, `sa_summary.json`, `qa_summary.json` — one summary per
  solver (instance, QUBO, preprocessing, theoretical minimum energy, per-run
  results, best solution).
- `demonstrator_<instance>_<encoding>.png` — one figure with three panels
  (SAT | SA | QA), each showing the solved board plus its best / minimum energy.
