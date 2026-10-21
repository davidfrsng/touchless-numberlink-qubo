# SAT solver

Exact reference solution of one instance with Glucose3 (PySAT) and a CEGAR loop
for cycles; wrapper around `src/sat/sat_solver.solve_sat`.

1. CNF clauses for coverage, at most one colour per cell, endpoints and the
   same-colour degree (1 for terminals, 2 for path cells).
2. Solve with Glucose3. CNF cannot express connectivity, so the result may
   still contain cycles.
3. CEGAR: detect cycles (BFS), forbid them with a no-good clause, re-solve
   until the solution is cycle-free.

The SAT solution is the gold standard: it validates the QUBO formulations
(`E_min` is the energy of the SAT solution) and gives the reference for the
verifier and the Hamming distances in the dataset.

## Usage

```bash
python experiments/sat_solver/run.py <instance_path>
```

Output: summary on the console (iterations, time) and the solution with a
figure in `results/sat_solver/<size>/<instance>/<timestamp>/`.
