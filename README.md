# Flow Free as a QUBO — Solving with Quantum and Simulated Annealing

Bachelor thesis code. This repository formulates the puzzle game **Flow Free** as a
**QUBO** (Quadratic Unconstrained Binary Optimization) problem and solves it with
**Simulated Annealing (SA)**, **Quantum Annealing (QA)** on D-Wave hardware, and a
**SAT** reference solver (Glucose3). It compares two QUBO encodings (*cell* and
*edge*), handles disconnected cycles via **CEGAR**, and benchmarks SA against QA
across a large instance pool.

---

## Quick start

```bash
# 1. clone
git clone <repo-url>
cd flowfree-qubo

# 2. (recommended) create a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. install all dependencies in one step
pip install -r requirements.txt

# 4. add your D-Wave token (ONLY needed for Quantum Annealing)
cp .env.example .env             # then edit .env and paste your token
```

That's it. **Simulated Annealing, the SAT solver and every offline analysis run
immediately without a token.** Only the Quantum Annealing experiments need a
D-Wave Leap API token in `.env` (get one free at
<https://cloud.dwavesys.com/leap/>). Python **3.10+** is recommended.

> **Windows:** the scripts print Unicode symbols (e.g. `★`). On the default
> console (cp1252) this raises `UnicodeEncodeError`. Run Python in UTF-8 mode —
> either set it once per shell with `set PYTHONUTF8=1` (PowerShell:
> `$env:PYTHONUTF8=1`), or launch scripts with `python -X utf8 …`. macOS/Linux
> are UTF-8 by default and need nothing.

### First run (no token required)

Start with the proof of concept — it solves one instance with all three solvers
and writes a three-panel figure plus one summary per solver:

```bash
cd Demonstrator && python run.py        # see Demonstrator/README.md
```

Or call the solvers directly:

```bash
# exact SAT reference solution for a 6x6 instance
python experiments/sat_solver/run.py 6x6

# Simulated Annealing on the same instance
python experiments/sa_solver/run.py 6x6
```

### Run a Quantum Annealing experiment (token required)

```bash
python experiments/cell_vs_edge_qa/run.py        # cell vs. edge on D-Wave
```

If the token is missing or still the placeholder, the QA scripts print
`DWAVE_API_TOKEN nicht gefunden` and stop — nothing else breaks.

---

## What the project does

Flow Free asks you to connect matching coloured endpoints with non-crossing paths
that fill the whole grid. This is encoded as a **feasibility QUBO** so that a
*minimum-energy* configuration corresponds to a valid solution.

- **Cell encoding** — one binary variable `x_{cell,colour}` per cell and colour.
  A fully correct formulation; its cubic degree term is quadratized with a
  **Rosenberg reduction** (auxiliary variables + penalty `M`).
- **Edge encoding** — variables on grid edges; natively quadratic, no auxiliary
  variables, fewer qubits and shorter chains. It is a **relaxation**, so every
  result is checked by the solution verifier.
- **CEGAR** (Counterexample-Guided Abstraction Refinement) — the QUBO cannot
  forbid closed loops directly. A sample is taken, disconnected cycles are found
  by BFS, a *no-good* penalty is added back into the QUBO, and the solver
  resamples until the sample is cycle-free (max 5 iterations).
- **Preprocessing** — three sound filters (endpoint fixing, Manhattan-distance,
  degree-consistency) shrink the variable set before the QUBO is built.
- **Verification** — a solution verifier checks all Flow Free rules (coverage,
  endpoints, degree, connectivity). Only verified solutions count as a success.

---

## Repository structure

| Path | Contents |
|------|----------|
| `data/` | All instances, grouped by grid size (`4x4/` … `10x10/`). ~97 instances, most copied from the Flow Free game. Same grid/colour count distinguished by version (`v1`, `v2`, …). |
| `experiments/` | One folder per experiment/tool, each with a `README.md` and a `run.py`. Parameters are hard-coded for reproducibility; results are saved incrementally. `run_all_tuning/` runs the whole tuning chain in the required order (penalty → SA → QA). |
| `src/` | All reusable logic: QUBO builders (`qubo/`), solver cores (`sa/`, `qa/`, `sqa/`, `sat/`), preprocessing (`heuristics/`), instance loading/verification (`flowfree/`), CEGAR (`qubo/cegar.py`), metrics/plotting utilities. |
| `results/` | Output per experiment: a timestamped subfolder with `summary.json` per run. `qpu_budget.json` tracks consumed QPU time. The runs reported in the thesis are version-controlled here. |
| `Test_Program/` | Local Flask **web demo** that runs the exact same pipeline live (see below). |
| `Demonstrator/` | CLI proof-of-concept: solves one instance with SAT, SA and QA under the tuned parameters. |
| `.env` | Your D-Wave token (git-ignored). Create it from `.env.example`. |

### Central QUBO files
- `src/qubo/qubo_cell.py` — cell encoding
- `src/qubo/qubo_edge.py` — edge encoding
- `src/qubo/cegar.py` — cycle handling
- `src/qubo/__init__.py` — encoding dispatcher

---

## Experiment catalogue

Every experiment is launched with `python experiments/<name>/run.py`. Results land
in `results/<name>/<timestamp>/`.

### Solvers
| Experiment | Description | Needs token |
|------------|-------------|:-----------:|
| `sat_solver` | Exact reference (Glucose3 + CEGAR): feasibility, reference solution, theoretical minimum energy. | no |
| `sa_solver` | Simulated Annealing: configurable encoding, penalties (A/B/M), reads, sweeps, seed, preprocessing, CEGAR. | no |
| `qa_solver` | Quantum Annealing on D-Wave: encoding, penalties, reads, anneal time, chain strength, spin-reversal, preprocessing, CEGAR. | **yes** |

### Tuning
| Experiment | Description | Needs token |
|------------|-------------|:-----------:|
| `penalty_tuning_{cell,edge}` | Grid sweep of the QUBO penalty weights (A/B/M) via SA. | no |
| `sa_tuning_{cell,edge}` | Tunes the reads × sweeps split at a fixed compute budget. | no |
| `qa_tuning_{cell,edge}` | Tunes chain strength and the anneal × reads schedule (train/test split). | **yes** |

### Research questions
| Experiment | Description | Needs token |
|------------|-------------|:-----------:|
| `sat_sa_qa_cell_baseline` | Minimal proof-of-concept baseline of all three solvers on one 4x4 instance. | **yes** |
| `cell_vs_edge_qa` | Head-to-head of both encodings under identical conditions across a hardness-sorted set. | **yes** |
| `sa_vs_qa` | Direct SA-vs-QA comparison on identical edge QUBOs (scaling). | **yes** |
| `limitations_edge` | "Where is the wall": largest solvable vs. embeddable instance. | **yes** |

### Analysis (all 0 QPU)
| Experiment | Description |
|------------|-------------|
| `instance_audit_{cell,edge}` | Offline embedding hardness per instance (chain length, qubits). |
| `proof_edge_correct` | Statistical check that the edge ground state contains no invalid configuration. |
| `phase_transitioning_sa` | Colour-density study: difficulty vs. number of colours at fixed grid. |
| `instance_creator` | Interactive editor to build and save new instances. |

---

## Evaluation metrics

The main reported metrics (see the thesis for full definitions):
- **Success rate** (verifier-based, with Wilson 95 % CI) — only solutions that
  pass the verifier count.
- **TTS₉₉** — time-to-solution at 99 % confidence, both wall-clock and QPU-time
  (QPU is primary; wall-clock is network-dominated).
- **ARPD** — average relative percentage deviation of the best energy from the
  theoretical minimum.
- **Chain-break fraction**, **chain strength**, and an energy-based tuning score
  (`p_gs − λ·resid`) used during hyperparameter tuning.

Paired significance tests: **Wilcoxon signed-rank** (continuous) and
**McNemar** (binary success), via `scipy.stats`.

---

## Proof of concept

`Demonstrator/` is the smallest possible end-to-end check: one Flow-Free
instance, solved by the SAT reference, Simulated Annealing and Quantum
Annealing under the tuned parameters of the thesis, all on the same QUBO with
the same preprocessing and CEGAR cycle handling. It re-implements nothing — it
only orchestrates the modules in `src/`.

```bash
cd Demonstrator
python run.py                                  # 4x4, cell encoding
python run.py --instance 7x7 --encoding edge   # largest grid solved by QA
```

Without a token SAT and SA still run and QA is reported as skipped. Expected
outputs and the reference runs are documented in `Demonstrator/README.md`.

---

## Web demo

A small local Flask tool runs the full pipeline interactively (preprocessing →
QUBO → SAT reference → embedding → sampling with CEGAR → verification) for all
three solvers and both encodings, with the thesis's tuned defaults. You can solve
built-in examples or draw your own puzzle (accepted only if SAT-verifiable).

```bash
python Test_Program/run.py
```

It is a demonstration/validation tool only — no thesis result depends on it.

---

## Notes

- **Reproducibility.** All experiment parameters are hard-coded and fixed seeds
  are used. Results are saved incrementally after each instance, so a crash never
  loses completed work.
- **QPU budget.** Quantum Annealing consumes limited D-Wave Leap time; consumed
  QPU time is tracked in `results/qpu_budget.json`.
- **Hardware.** QA targets the D-Wave `Advantage2_system1` (Zephyr topology).
- Do **not** commit your `.env` — it is git-ignored and holds your private token.
