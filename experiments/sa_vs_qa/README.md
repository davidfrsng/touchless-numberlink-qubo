# SA vs. QA

Direkter SA-vs-QA-Vergleich auf identischem QUBO (ein Encoding): gleiches
Preprocessing, gleiche Penalties, gleiches CEGAR - nur die Loesungs-Hardware
unterscheidet sich. Jeder Solver faehrt mit seiner eigenen getunten,
hartkodierten Konfiguration ("best vs best").

## Aufruf

```bash
python run.py [instanz ...] [--KEY=VALUE ...]
```

Output: `results/sa_vs_qa/<timestamp>/` (summary.json, inkrementell).

## Weitere Skripte

`src/sa_vs_qa/make_ba_plots.py` und `make_summary_table.py` (BA-Plots und
LaTeX-Tabelle aus dem neuesten Lauf) werden direkt von dort gestartet;
Auswertung in `analyze.py`/`visualize.py` ebenda.
