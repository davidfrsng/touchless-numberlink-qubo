# Gemeinsamer Datensatz: final_experiment + cycle_static_local

Ein vollstaendiger Datensatz beider Experimente zum Weitergeben und fuer
eigene Analysen: jede Instanz, jeder Run, jede Iteration, jeder einzelne Read
mit Bitstring, alle Parameter, Embeddings und die Original-Records. Der
Datensatz bringt sein eigenes README mit Datenverzeichnis mit (aus
`src/dataset/schema.py` und `src/dataset/readme.py` erzeugt).

## Quellen

| Lauf | Arme | gilt fuer |
|---|---|---|
| `results/final_experiment/2026-10-18_17-59-00` (Hauptlauf) | alle 4, alle Annealing-Zeiten | alles |
| `results/cycle_static_local/2026-10-19_15-19-14` | alle 4 (SA mit Temperatur aus dem CEGAR-QUBO) | QA cell, QA edge |
| `results/cycle_static_local/2026-10-20_13-38-17_job224682` | SA cell (feste Temperatur) | SA cell |
| `results/cycle_static_local/2026-10-20_13-38-17_job224683` | SA edge (feste Temperatur) | SA edge |

Alle Laeufe kommen vollstaendig hinein; `primary` markiert den gueltigen Lauf
pro Arm, `sa_temperature` die SA-Variante. Smoke- und Mock-Laeufe nicht.

## Tabellen

| Tabelle | eine Zeile = | Schluessel |
|---|---|---|
| `instances` | Instanz: Merkmale, Endpunkte, Loesung, Quelltext | instance |
| `instance_arm` | Instanz x Arm x Zeit: Parameter, QUBO, Loesung als Bitstring, Embedding, Kennzahlen des Hauptlaufs | instance, arm, annealing_time_us |
| `runs` | Run des Hauptlaufs | + run_index (run_uid) |
| `cycle_runs` | gescheiterter Run in einem Zyklus-Lauf: Ausloeser, cegar, control | run_uid + cycle_run |
| `iterations` | Sampling-Aufruf | run_uid + cycle_run, branch, it (iteration_uid) |
| `cycle_instance_arm` | Instanz x Arm x Zyklus-Lauf: CEGAR gegen Kontrolle | instance, arm, annealing_time_us, cycle_run |
| `reads` | ein Read: Energien, Verletzungen (neue Definition) | iteration_uid, read |
| `reads_samples` | Bitstring eines Reads (np.packbits) | iteration_uid, read |
| `sample_variables` | Variablenreihenfolge der Bitstrings einer Iteration | iteration_uid |
| `embeddings` | QA-Embedding (Basis und Re-Embeddings) | embedding_sha256 |

Dazu `csv/` (kleine Tabellen), `meta/` (alle Dateien der Run-Verzeichnisse
ausser `raw/`, READMEs, Code der Definitionen), `README.md`,
`dataset_manifest.json` (Zeilen, Spalten, SHA-256 jeder Datei, Code-Stand).

Verletzungen eines Reads (coverage, degree, echte Zyklen, Bruchstuecke, bei
edge zusaetzlich die Kanten-Sicht) kommen aus `src/qubo/violations.py`: fuer
cell und edge gleich auf dem dekodierten Spielfeld nach der formalen
Definition, Endpunkte nie verletzt, nur geschlossene Ringe ohne Endpunkt sind
Zyklen. Tests: `tests/test_violations.py`.

## Ausfuehren

```bash
# auf remote.cip.ifi.lmu.de (Rohdaten liegen dort), ca. 1-2 h
cd ~/paper-flowfreeQUBO/slurm && sbatch dataset.sbatch          # -> results/dataset
# lokal, klein
python experiments/dataset/run.py --test --instances=5x7_normal_v5 \
       --cycle_runs=2026-10-19_15-19-14,2026-10-20_13-38-17_job224683
```

Der Build bricht ab (Exit 3), wenn ein Record-Feld keine Spalte im Schema hat
oder Records und Rohdaten sich widersprechen (Anzahl Reads, Energie-Statistik,
E_best, Reads bei E_min, geloest, Chain-Breaks, beta_range, Basis-Energien,
Embedding-Hashes, E_min, Instanz-Hashes). Er schreibt zuerst nach
`<out>.partial` und benennt erst am Ende um.

## Tests

- `tests/test_violations.py`: Verletzungs-Definitionen auf handgebauten
  Spielfeldern und echten Reads (17 Tests).
- `tests/test_build.py`: Schema-Pruefung, Abgleich Record <-> Rohdaten (jede
  manipulierte Kennzahl wird erkannt), kleiner Build, und jede in einen
  fertigen Datensatz eingebaute Verfaelschung wird von `check_dataset.py`
  gefunden.
- `tests/check_dataset.py <dir> [--all_raw]`: prueft einen gebauten Datensatz
  unabhaengig vom Build-Code (Dateien und Hashes, Schluessel und Verweise,
  Vollstaendigkeit gegen die Records, jede Zeile gegen die Rohdaten inkl.
  neu gebautem CEGAR-QUBO, alle abgeleiteten Spalten und Aggregate). Laeuft
  im sbatch-Skript automatisch nach dem Build.
