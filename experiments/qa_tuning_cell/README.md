# QA Tuning (Cell)

QA-Hyperparameter-Tuning (cell-Encoding, pure forward QA) mit
TRAIN/TEST-Generalisierung. Getunt werden Chain-Strength (cs_prefactor) und
die gekoppelte Achse Anneal-Zeit x num_reads; das Embedding wird klassisch
(0 QPU) pro Instanz gewaehlt. Penalties kommen aus penalty_tuning_cell.

## Aufruf

```bash
python run.py [--KEY=VALUE ...]
```

Output: `results/qa_tuning_cell/...` (Scan +
`_generalization/<timestamp>/summary.json` mit best_config, die von den
Folge-Experimenten eingelesen wird).

## Weitere Skripte

`src/qa_tuning_cell/run_all.py` (Verkettung Penalty-Stufe + QA-Stufe) und
`extend_pause_grid_test.py` (Mini-Test zum Vervollstaendigen des
Pause-Grids, schreibt `pause_grid_test.json` in diesen Ordner) werden
direkt aus `src/qa_tuning_cell/` gestartet.
