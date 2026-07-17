# QA Tuning (Edge)

QA-Hyperparameter-Tuning (edge-Encoding, pure forward QA) mit
TRAIN/TEST-Generalisierung. Edge-Fork von qa_tuning_cell mit identischer
Tuning-Mechanik - nur Encoding und Strafparameter unterscheiden sich
(kein M). Penalties kommen aus penalty_tuning_edge.

## Aufruf

```bash
python run.py [--KEY=VALUE ...]
```

Output: `results/qa_tuning_edge/...` (Scan +
`_generalization/<timestamp>/summary.json` mit best_config, die von den
Folge-Experimenten eingelesen wird).

## Weitere Skripte

`src/qa_tuning_edge/run_all.py` (Verkettung Penalty-Stufe + QA-Stufe) und
`eval_edge_qa.py` (feste getunte Config ausfuehren, schreibt
`eval_edge_qa.json` in diesen Ordner) werden direkt aus
`src/qa_tuning_edge/` gestartet.
