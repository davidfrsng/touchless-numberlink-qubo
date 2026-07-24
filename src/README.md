# src/ — reusable library code

Shared logic imported by the experiments. Nothing here is run directly.

| Path | Contents |
|------|----------|
| `qubo/` | QUBO builders: `qubo_cell.py` (cell encoding), `qubo_edge.py` (edge encoding), `cegar.py` (cycle no-goods), `ground_state.py` (SAT-based theoretical minimum), `__init__.py` (encoding dispatcher) |
| `sa/` | Simulated Annealing core + CEGAR loop |
| `qa/` | Quantum Annealing: embedding, sampling, unembedding, D-Wave access |
| `sqa/` | Simulated Quantum Annealing (path-integral) — exploratory, not used in the thesis |
| `sat/` | SAT reference solver (Glucose3 + CEGAR) |
| `heuristics/` | Preprocessing filters (endpoint / Manhattan-distance / degree-consistency) |
| `flowfree/` | Instance loading and the solution verifier |

Shared utilities live directly in `src/`: metrics (`benchmark_stats.py`),
plotting (`visualize.py`, `theme.py`), QPU-budget tracking (`qpu_budget.py`),
CLI/experiment helpers (`experiment_utils.py`). Per-experiment plot/table
scripts live under `src/<experiment>/`.
