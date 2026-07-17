# Phase Transitioning (SA)

Phase-Transition-Studie: Wie viele Terminal-Paare (Farben) bei fester
Gittergroesse liefern die beste Performance (kleinste TTS_99)? 17 Instanzen
(nur 6x6, 3-7 Farben) werden mit dem getunten Simulated-Annealing-Solver
geloest (0 QPU), einmal mit und einmal ohne Preprocessing.

## Aufruf

```bash
python run.py [--qubo=edge] [--no-filter] [--KEY=VALUE ...]
```

Output: `results/phase_transitioning_sa/<timestamp>/` (summary.json).

## Weitere Skripte

`src/phase_transitioning_sa/run_edge_both.py` (beide Laeufe mit/ohne Filter
nacheinander) und `make_ba_plots.py` (BA-Plots) werden direkt von dort
gestartet; Auswertung in `analyze.py`/`visualize.py` ebenda.
