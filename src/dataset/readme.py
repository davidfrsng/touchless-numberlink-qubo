"""README des Datensatzes: feste Erklaerungen + Datenverzeichnis aus dem Schema."""
from .schema import KEYS, TABLES

ONE_ROW = {
    "instances": "eine Instanz (Endpunkte, Loesung, Merkmale, Quelltext)",
    "instance_arm": "Instanz x Arm x Annealing-Zeit: QUBO, Loesung als Bitstring, Embedding, "
                    "Kennzahlen des Hauptlaufs",
    "runs": "ein Run des Hauptlaufs (10 pro Instanz x Arm x Zeit)",
    "cycle_runs": "ein gescheiterter Basis-Run in einem Zyklus-Lauf: Ausloeser, CEGAR- und "
                  "Kontroll-Zweig",
    "iterations": "ein Sampling-Aufruf (Basis-Iteration oder Zusatziteration eines Zweigs)",
    "cycle_instance_arm": "Instanz x Arm x Zyklus-Lauf: Vergleich CEGAR gegen Kontrolle",
    "reads": "ein Read (eine Zeile einer Rohdatei) mit Energien und Verletzungen",
    "reads_samples": "der Bitstring eines Reads (gepackt)",
    "sample_variables": "Variablenreihenfolge der Bitstrings einer Iteration",
    "embeddings": "ein QA-Embedding (Basis oder Re-Embedding)",
}

TEXT = r"""# Datensatz Flow Free als QUBO: final_experiment + cycle_static_local

Vollstaendiger Datensatz beider Experimente: jede Instanz, jeder Run, jede
Iteration und jeder einzelne Read (inklusive Bitstring), alle Parameter,
Embeddings und die Original-Records. Gebaut mit `experiments/dataset/run.py`
(Code: `src/dataset/`), geprueft mit `experiments/dataset/tests/check_dataset.py`.

## Dateien

{files}

Alle Tabellen liegen als Parquet vor (`pandas.read_parquet`), die kleinen
zusaetzlich als CSV in `csv/` (Listen als JSON, Binaerdaten als Hex).
`dataset_manifest.json` enthaelt Zeilenzahlen, Spalten, Schluessel und die
SHA-256 jeder Datei sowie den Code-Stand des Builds.

## Herkunft

- **Hauptlauf** `results/{base_run}` (final_experiment): 103 Instanzen mit
  eindeutiger Loesung, je 10 Runs pro Arm; SA (100 Reads x 32.000 Sweeps) und
  QA (Advantage2_system1, 1000 Reads, Annealing-Zeiten 20/50/100/200/400 µs);
  je Run genau eine Iteration. In allen Tabellen `cycle_run = 'base'`,
  `branch = 'base'`, `it = 1`.
- **Zyklus-Laeufe** (cycle_static_local): setzen jeden gescheiterten Basis-Run
  (Status `no_ground_state`; SA, QA nur bei 400 µs) fort. Iteration 1 ist die
  Basis-Iteration des Hauptlaufs. Enthalten ihre Reads mit der niedrigsten
  Energie echte Zyklen (Ausloeser), laufen zwei Zweige im Gleichschritt:
  **cegar** (Basis-QUBO plus ein Strafterm pro gefundenem, noch nicht
  bestraftem Zyklus) und **control** (Basis-QUBO ohne Zyklus-Terme, gleich viele
  Iterationen, Ende bei der ersten Loesung). Hoechstens 10 Iterationen; bringt
  eine Iteration keinen neuen Zyklus, folgt noch genau eine, bringt auch die
  keinen, endet der CEGAR-Zweig.

{cycle_runs}

  `primary = True` markiert pro Arm den gueltigen Lauf. Der erste Lauf liess
  SA die Temperatur (`beta_range`) aus dem jeweils gesampelten QUBO waehlen,
  dadurch startete der CEGAR-Zweig heisser (`sa_temperature = 'auto'`); die
  SA-Laeufe danach nutzen in beiden Zweigen fest den `beta_range` des
  Basis-QUBOs (`'base'`). Beide Varianten sind vollstaendig enthalten.

## Zusammenhaenge

```
instances (instance)
  └─ instance_arm (instance, arm, annealing_time_us)
       └─ runs (… + run_index; run_uid)
            ├─ cycle_runs (run_uid + cycle_run)
            └─ iterations (run_uid + cycle_run, branch, it; iteration_uid)
                 ├─ reads (iteration_uid, read)
                 ├─ reads_samples (iteration_uid, read)
                 └─ sample_variables (iteration_uid)
cycle_instance_arm (instance, arm, annealing_time_us, cycle_run)
embeddings (embedding_sha256) <- instance_arm.embedding_sha256, iterations.embedding_sha256
```

`annealing_time_us` ist bei SA leer. Fuer Joins am besten die ganzzahligen
Schluessel `run_uid` und `iteration_uid` verwenden; die natuerlichen
Schluesselspalten stehen trotzdem in jeder Tabelle.

## Definitionen

**Energie.** `energy` ist die Energie eines Reads auf dem QUBO, auf dem
gesampelt wurde (im CEGAR-Zweig mit Zyklus-Termen), `base_energy` die Energie
auf dem Basis-QUBO ohne Zyklus-Terme; nur `base_energy` ist zwischen Zweigen
vergleichbar. `E_min` ist die Energie der eindeutigen Loesung (Grundzustand,
Zyklus-Terme aendern ihn nicht). Kein Read liegt unter E_min.

**Geloest.** Eine Iteration ist geloest (`solved`), wenn ein Read bei E_min
gueltig ist. Weil die Loesung eindeutig ist, ist das genau die Referenzloesung.

**Verletzungen eines Reads** (Spalten in `reads`, und als `best_*` fuer den
Read mit der niedrigsten Energie). Fuer cell und edge gleich, auf dem
dekodierten Spielfeld nach der formalen Definition (Paper, Problem
Definition: Grad G1, Zusammenhang G2, Coverage P5, keine Selbstberuehrung P6):

- Jede freie Zelle traegt die Menge der Farben, die ihr der Read gibt (cell:
  x_v,c = 1; edge: Farben der anliegenden aktiven Kanten). Endpunkte tragen
  per Definition ihre Farbe und sind nie verletzt.
- `coverage`: freie Zellen ohne Farbe (`coverage_empty`) oder mit mehreren
  Farben (`coverage_multi`).
- `degree`: (Zelle, Farbe)-Paare mit falscher Zahl gleichfarbiger Nachbarn
  (Endpunkt genau 1, sonst genau 2). Eine mehrfarbige Zelle zaehlt fuer jede
  ihrer Farben als Nachbar. Ein Pfad, der sich selbst beruehrt, verletzt den
  Grad, auch im Edge-Encoding.
- `n_cycles`, `cycle_lengths`: **echte Zyklen** = Zusammenhangskomponente einer
  Farbe ohne Endpunkt, in der jede Zelle genau 2 gleichfarbige Nachbarn hat
  (geschlossener Ring). Pfade, Bruchstuecke, Bloecke und Ringe, die an einem
  Pfad oder Endpunkt haengen, sind keine Zyklen.
- `disconnected_cells`: freie (Zelle, Farbe)-Paare in einer Komponente, die
  nicht beide Endpunkte ihrer Farbe enthaelt und kein echter Zyklus ist
  (Bruchstuecke, abgerissene Pfade).
- nur edge, Sicht der Kanten (was das Edge-QUBO bestraft): `edge_degree`
  zaehlt (Zelle, Farbe)-Paare mit falscher Zahl aktiver Kanten, `edge_cycles`
  echte Zyklen auf den aktiven Kanten (`find_genuine_cycles`, genau der
  Ausloeser von CEGAR).
- `class`: `solution`, wenn auf dem Spielfeld nichts verletzt ist; `cycle`,
  wenn es mindestens einen echten Zyklus gibt; sonst `invalid`. Ein
  edge-Read kann `solution` sein und trotzdem ueber E_min liegen (fehlende
  Kante, siehe `edge_degree`); geloest heisst deshalb `solution` **und**
  E = E_min.
- `correct_cells`: freie Zellen mit genau der Farbe der Loesung;
  `hamming`: logische Variablen (ohne Hilfsvariablen und ohne fixierte
  Endpunkt-Variablen), die von der Loesung abweichen.

Die Spalten `best_read_valid` und `best_read_violations_*` in `iterations`
stammen vom alten Verifier der Experimente. Dessen Kategorie `cycle` zaehlt
jede vom ersten Endpunkt unerreichbare Zelle (also auch Bruchstuecke); fuer
Zyklen `n_cycles` bzw. `best_n_cycles` verwenden.

**Kennzahlen.** `p_gs` = Anteil der Reads bei E_min. TTS99 = t * ln(0.01) /
ln(1 - p) mit p = 0 -> unendlich (`inf`); im Hauptlauf ist t die Zeit pro
Read (QA: QPU-Access-Zeit, SA: CPU-Zeit) und p = p_gs gepoolt ueber die Runs,
in `cycle_instance_arm` ist t die mittlere Rechenzeit der Zusatziterationen
eines Runs und p der Anteil geloester Runs. ARPD = (E - E_min) / |E_min| * 100
auf dem Basis-QUBO; ARPD pro Read laesst sich aus `base_energy` und `E_min`
berechnen.

## Bitstrings

`reads_samples.sample_packed` enthaelt die Bits eines Reads in der Reihenfolge
`sample_variables.variables` derselben Iteration (`np.packbits`, big-endian).
Variablen-IDs < `instance_arm.n_logical` sind logisch (cell: x_v,c mit
v = (y*W + x)*k + c; edge: Kanten-Variablen in der Reihenfolge von
`qubo.qubo_edge.enumerate_edge_vars`), alle anderen Hilfsvariablen (Rosenberg,
Zyklus-Kaskaden). Die Loesung steht genauso in `instance_arm.solution_packed`
ueber `solution_variables`.

```python
import numpy as np, pandas as pd
d = "."   # Ordner des Datensatzes
it  = pd.read_parquet(f"{{d}}/iterations.parquet")
var = pd.read_parquet(f"{{d}}/sample_variables.parquet").set_index("iteration_uid")
smp = pd.read_parquet(f"{{d}}/reads_samples.parquet", filters=[("iteration_uid", "==", 0)])
order = var.loc[0, "variables"]
bits = np.unpackbits(np.frombuffer(smp.sample_packed[0], np.uint8))[:len(order)]
read0 = dict(zip(order, bits))          # {{variable: 0/1}} des ersten Reads
```

Gross sind nur `reads` und `reads_samples`; mit `columns=[...]` und
`filters=[...]` laedt `pandas.read_parquet` nur den benoetigten Teil.

## meta/

Alle Dateien der Run-Verzeichnisse ausser den Rohdateien (`raw/`): config.json
mit allen Parametern, manifest.json, preflight.json, environment.json, die
Original-Records (`runs_*.jsonl`, `triggers_*.jsonl`, `iterations_*.jsonl`),
die Basis-QUBOs (`qubos/`), die Basis-Embeddings (`embeddings/`), der
Hardware-Graph, Budget und Logs{analysis_note}.
Dazu in `meta/docs/` die READMEs beider Experimente und der Code der
Verletzungs- und Zyklen-Definitionen. Das CEGAR-QUBO einer Iteration ist das
Basis-QUBO plus die Zyklus-Terme aller vorigen `cycles_added` des Zweigs
(`qubo.add_cycle_penalty`, P = A, M_ros = 2P).

## Datenverzeichnis

{dictionary}
"""


def write_readme(out, manifest):
    t = manifest["tables"]
    files = ["| Datei | eine Zeile = | Zeilen | Schluessel |", "|---|---|---|---|"]
    for name in TABLES:
        files.append(f"| `{name}.parquet` | {ONE_ROW[name]} | {t[name]['rows']} | "
                     f"{', '.join(KEYS[name])} |")
    cr = ["| Zyklus-Lauf | Arme | primaer fuer | SA-Temperatur |", "|---|---|---|---|"]
    for k, v in manifest["sources"]["cycle_runs"].items():
        cr.append(f"| `{k}` | {', '.join(v['arms'])} | {', '.join(v['primary_arms'])} | "
                  f"{v['sa_temperature']} |")
    dic = []
    for name, cols in TABLES.items():
        dic += [f"### {name}", "", f"Eine Zeile = {ONE_ROW[name]}. Schluessel: "
                f"{', '.join(KEYS[name])}.", "", "| Spalte | Typ | Beschreibung |",
                "|---|---|---|"]
        dic += [f"| `{c}` | {typ} | {desc} |" for c, typ, desc in cols]
        dic.append("")
    # die vorab festgelegte Auswertung nur nennen, wenn sie wirklich in meta/ liegt
    has_analysis = (out / "meta" / manifest["sources"]["base_run"] / "analysis" / "analysis.json").exists()
    note = (" sowie die vorab festgelegte Auswertung des Hauptlaufs (`analysis/`: report.md, "
            "analysis.json)") if has_analysis else ""
    text = TEXT.format(files="\n".join(files), base_run=manifest["sources"]["base_run"],
                       cycle_runs="\n".join("  " + line for line in cr),
                       dictionary="\n".join(dic), analysis_note=note)
    (out / "README.md").write_text(text, encoding="utf-8")
