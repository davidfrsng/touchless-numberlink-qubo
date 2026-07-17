# QA-Solver-Experiment

EINE konsolidierte `run.py` fuer alle Instanzgroessen.
Profil-Auswahl erfolgt automatisch anhand `inst.WIDTH x inst.HEIGHT`.

## Pipeline pro Lauf

1. **Instanz laden** (`load_instance`)
2. **Profil waehlen** aus `PROFILES[size]` (oder `DEFAULT_PROFILE`)
3. **CLI-Overrides anwenden** (`--KEY=VALUE`)
4. **Output-Ordner anlegen** `results/qa_solver/<size>/<timestamp>/`
   (wird automatisch erzeugt falls nicht vorhanden)
5. **Preprocessing-Filter** (endpoint + manhattan + degree_consistency)
6. **QUBO bauen** (`build_qubo` mit `allowed`-Filter)
7. **Embedding** einmalig (FixedEmbeddingComposite, Seed 42)
8. **Sampling-Loop** auf `Advantage2_system1` (`NUM_RUNS x num_reads`)
9. **Verifizieren + Kategorisieren** (coverage/endpoint/degree/cycle)
10. **Aggregieren + Mathematische Analyse** (`analyze_runs`)
11. **QPU-Budget tracken** (`results/qpu_budget.json`)
12. **Plot + JSON-Outputs** speichern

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

# Filter deaktivieren
python run.py data/4x4/normal/v1 --no-filter

# Beliebige Profil-Felder spontan ueberschreiben:
python run.py data/7x7/normal/v1 --A=10 --M=18
python run.py data/5x5/normal/v1 --num_runs=20 --annealing_time_us=100
python run.py data/4x4/normal/v1 --use_uniform_torque=true
```

## PROFILES (Konstanten oben im Skript)

| Groesse | num_runs | num_reads | A / B / M | anneal | uniform_torque |
|---|---|---|---|---|---|
| 4x4 | 10 | 1000 | 6 / 2 / 10 | 20 us | nein |
| 5x5 | 10 | 1000 | 6 / 2 / 10 | 20 us | ja (1.6) |
| 6x6 | 10 | 2500 | 8 / 3 / 14 | 20 us | ja (1.6) |
| 7x7 | 10 | 2500 | 8 / 3 / 14 | 20 us | ja (1.6) |

Unbekannte Groesse → `DEFAULT_PROFILE`-Fallback mit Warnung.

**Penalty-Regeln:** A > 2B und M > 4B muessen strikt eingehalten werden.

## Output pro Lauf

```
results/qa_solver/<size>/<timestamp>/
  ├── qa_<instance>.png    Bestes Sample visualisiert
  ├── summary.json         Vollstaendige Parameter + per-run-Details
  └── analysis.json        Mathematische Auswertung (Energie, Erfolg,
                            Chain-Quality, Violations)
```

Plus:
- `results/qpu_budget.json` wird automatisch fortgeschrieben

## Override-Schluessel

Jedes Feld im PROFILES-Dict ist via `--KEY=VALUE` ueberschreibbar:

| Key | Typ | Bedeutung |
|---|---|---|
| `num_runs` | int | Anzahl unabhaengiger Sample-Aufrufe |
| `num_reads` | int | Samples pro Aufruf |
| `A`, `B`, `M` | float | Penalty-Werte |
| `annealing_time_us` | int | Anneal-Zeit (D-Wave Default: 20) |
| `use_uniform_torque` | bool | uniform_torque_compensation aktivieren |
| `cs_prefactor` | float | Faktor fuer uniform_torque_compensation |

Type-Coercion ist automatisch (`bool` aus "true"/"false", `int`/`float`
aus String).

## Tuning-Reihenfolge wenn Erfolgsrate niedrig

1. **`analysis.json -> violations.by_category_total`** ansehen:
   - **endpoint** dominant → `A` erhoehen
   - **degree/cycle** dominant → `B` erhoehen (A und M dabei mitziehen)
   - **coverage** dominant → `M` erhoehen
2. Regeln **A > 2B** und **M > 4B** strikt einhalten
3. **`chain_quality.max_chain_break_fraction_seen`**:
   - > 5% → `--cs_prefactor=1.8` oder `2.0`
   - < 1% und Erfolg trotzdem niedrig → Penalties skalieren, nicht Chains
4. Erst wenn alles oben nicht hilft: `--annealing_time_us=100` probieren
