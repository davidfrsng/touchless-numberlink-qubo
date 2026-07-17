# Hybrid Reverse Solver

Vergleicht pro Instanz getuntes pure forward QA gegen einen Hybrid
(getuntes SA liefert die Start-Loesung, Reverse Annealing auf der QPU
verfeinert sie, danach dasselbe CEGAR). Identisches QUBO, Preprocessing,
Embedding und Penalties - nur der Anneal-Pfad unterscheidet sich. Misst
explizit den SA->RA-Uplift (Verstoss-Delta, Rescue, Energie-Delta).

## Aufruf

```bash
python run.py [--KEY=VALUE ...]
```

Output: `results/hybrid_reverse_solver/<timestamp>/` (summary.json).
Kern-Logik: `src/hybrid_reverse_solver/`.
