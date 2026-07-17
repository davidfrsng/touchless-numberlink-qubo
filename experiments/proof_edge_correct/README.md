# Proof Edge Correct

Statistischer Nachweis (klassisch, 0 QPU), dass das edge-Encoding auf echten
Flow-Free-Instanzen keine ungueltige Konfiguration als energetisch optimal
zulaesst: SA sampelt das edge-QUBO ohne CEGAR, jeder Read auf theo_min wird
mit dem Solution-Verifier geprueft. Ergebnis: Anteil exakter Instanzen mit
Wilson-95%-CI; nicht erreichte Instanzen werden als inconclusive gelistet.

## Aufruf

```bash
python run.py [--KEY=VALUE ...]
```

Output: `results/proof_edge_correct/<timestamp>/` (summary.json).
