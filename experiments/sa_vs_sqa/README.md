# SA vs. SQA

QPU-freier Mechanismus-Test: Simulated Annealing (thermisches Hopping) gegen
Simulated Quantum Annealing (Pfadintegral-QMC, simuliertes Tunneln) auf
identischem QUBO, identischen Baseline-Parametern und gematchtem
Compute-Budget - der einzige Unterschied ist das Transversalfeld.

## Aufruf

```bash
python run.py [--KEY=VALUE ...]
```

Output: `results/sa_vs_sqa/<timestamp>/` (summary.json). Auswertung:
`src/sa_vs_sqa/` (analyze.py, visualize.py, wsc.py).
