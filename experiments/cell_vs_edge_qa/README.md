# Cell vs. Edge (QA)

Direkter Cell-vs-Edge-Vergleich mit reinem forward Quantum Annealing:
faehrt einen nach Haerte sortierten Instanz-Satz fuer BEIDE Encodings unter
identischen Bedingungen (getunte Parameter aus qa_tuning_<enc>) und sammelt
das volle Benchmark-Metrik-Set pro (Instanz, Encoding).

## Aufruf

```bash
python run.py [instanz ...] [--KEY=VALUE ...]
```

Output: `results/cell_vs_edge_qa/<timestamp>/` (summary.json, inkrementell).

## Weitere Skripte

Die Zusatz-Skripte (Anneal-Time-Sweep, Aux-Sweep, Tabellen- und Plot-
Generatoren, run_extra) liegen in `src/cell_vs_edge_qa/` und werden direkt
von dort gestartet, z.B. `python src/cell_vs_edge_qa/plot_sweep.py`.
