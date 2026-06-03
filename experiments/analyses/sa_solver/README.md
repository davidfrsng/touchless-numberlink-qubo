# SA-Solver-Experiment

EINE konsolidierte `run.py` fuer alle Instanzgroessen. Spiegelt die
Struktur der QA-`run.py` 1:1 - selbe Preprocessing-Pipeline, selbe
Profil-Auswahl, selbes Override-System. Damit ist QA <-> SA strukturell
direkt vergleichbar.

## Pipeline pro Lauf

1. **Instanz laden** (`load_instance`)
2. **Profil waehlen** aus `PROFILES[size]` (oder `DEFAULT_PROFILE`)
3. **CLI-Overrides anwenden** (`--KEY=VALUE`)
4. **Output-Ordner anlegen** `results/sa_solver/<size>/<timestamp>/`
   (wird automatisch erzeugt falls nicht vorhanden)
5. **Preprocessing-Filter** (endpoint + manhattan + degree_consistency)
6. **QUBO bauen + loesen** ueber `solve(inst, ..., allowed=...)`
   aus `src/sa/sa_solver_easy.py` (reicht allowed an `build_qubo` durch)
7. **Verifizieren + Kategorisieren** (coverage/endpoint/degree/cycle)
8. **Aggregieren + Mathematische Analyse** (`analyze_runs`)
9. **Plot + JSON-Outputs** speichern

Der Solver selbst ist `dwave-samplers.SimulatedAnnealingSampler`,
also CPU-only - kein QPU-Budget-Tracking noetig.

## Aufruf

```bash
# Standard mit Default-Profil
python run.py <instance_path>

# Beispiele:
python run.py data/4x4/normal/v1
python run.py data/5x5/normal/v1
python run.py data/6x6/normal/v1
python run.py data/7x7/normal/v1

# Override num_reads (2. Positional-Argument)
python run.py data/7x7/normal/v1 5000

# Filter deaktivieren (haerterer Test fuer SA)
python run.py data/7x7/normal/v1 --no-filter

# Beliebige Profil-Felder spontan ueberschreiben:
python run.py data/7x7/normal/v1 --num_sweeps=16000
python run.py data/4x4/normal/v1 --A=50 --B=20 --M=300
python run.py data/5x5/normal/v1 --num_runs=20 --seed_base=100
```

## PROFILES (Konstanten oben im Skript)

| Groesse | num_runs | num_reads | num_sweeps | A / B / M |
|---|---|---|---|---|
| 4x4 | 10 | 2000 | 8000 | 50 / 20 / 300 |
| 5x5 | 10 | 2000 | 8000 | 50 / 20 / 300 |
| 6x6 | 10 | 2000 | 8000 | 50 / 20 / 300 |
| 7x7 | 10 | 2000 | 8000 | 50 / 20 / 300 |

SA hat keine Hardware-Aufloesungs-Probleme, daher koennen die
Penalties groesser sein als bei QA. Die QA-Skala (z.B. A=6/B=2/M=10)
funktioniert aber auch.

## Output pro Lauf

```
results/sa_solver/<size>/<timestamp>/
  ├── sa_<instance>.png    Bestes Sample visualisiert
  ├── summary.json         Vollstaendige Parameter + per-run-Details
  └── analysis.json        Mathematische Auswertung (Energie, Erfolg,
                            TTS_99, Violations)
```

## Override-Schluessel

| Key | Typ | Bedeutung |
|---|---|---|
| `num_runs` | int | Anzahl unabhaengiger SA-Laeufe (verschiedene Seeds) |
| `num_reads` | int | Sample-Wiederholungen pro Sweep-Schedule |
| `num_sweeps` | int | Sweep-Anzahl im SA-Schedule |
| `A`, `B`, `M` | float | Penalty-Werte |
| `seed_base` | int | Basis-Seed (Lauf r benutzt `seed_base + r`) |

Type-Coercion ist automatisch.

## Vergleichbarkeit mit QA

- Selbe Preprocessing-Filter (`endpoint+manhattan+degree_consistency`)
- Selber QUBO-Builder mit `allowed`-Filter
- Selbe Energie-Skala (durch identische A/B/M-Werte bei Bedarf
  per `--A=6 --B=2 --M=10` auf QA-Niveau setzen)
- Selbe Verifikation + Kategorisierung
- Selbes `analysis.json`-Schema (Energie-, Time-, Success-,
  Violation-Bloecke)

Damit ist ein fairer Speed-/Quality-Benchmark QA vs SA moeglich.
