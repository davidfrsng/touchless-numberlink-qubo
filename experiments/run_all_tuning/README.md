# Run All Tuning

Treiber, der die komplette Tuning-Kette fuer beide Encodings in einem Lauf
ausfuehrt: Penalty -> SA -> QA. Die Reihenfolge ist zwingend, weil das SA- und
das QA-Tuning die beste Penalty automatisch aus dem neuesten
`penalty_tuning_<enc>`-Lauf einlesen. Penalty- und SA-Tuning sind rein
klassisch (0 QPU); nur die beiden QA-Stufen nutzen die QPU.

Startet die sechs Stufen als Unterprozesse und bricht ab, sobald eine mit einem
Fehlercode endet. Schreibt selbst keine Ergebnisse - jede Stufe legt ihre
eigenen unter `results/<experiment>/` ab.

## Aufruf

```bash
python run.py [--skip_edge]
```

`--skip_edge`: nur die cell-Stufen (Penalty/SA/QA cell), edge wird
uebersprungen, z.B. wenn edge bereits getunt vorliegt.

Output: keiner - siehe `results/penalty_tuning_{cell,edge}/`,
`results/sa_tuning_{cell,edge}/` und `results/qa_tuning_{cell,edge}/`.
