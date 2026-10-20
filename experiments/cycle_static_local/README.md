# CEGAR auf den Reads mit der niedrigsten Energie (cycle_static_local)

Bringt es etwas, Zyklen auch dann per CEGAR zu verbieten, wenn ein Run den
Grundzustand **nicht** erreicht? Im Hauptlauf (`final_experiment`) griff CEGAR
nur bei Reads mit E = E_min und löste deshalb nie aus: Jede Instanz hat genau
einen Grundzustand, die Lösung. Gescheiterte Runs enthalten in ihren besten
Reads aber oft echte Zyklen, bei SA in 79–86 % der Fälle, bei QA (400 µs) in
15–16 %. Dieses Experiment wendet CEGAR auf genau diese Zyklen an und
vergleicht mit einer **Kontrolle**, die gleich oft neu sampelt, aber ohne
Zyklus-Terme. So zeigt sich, ob ein Gewinn vom Zyklus-Term kommt oder nur von
mehr Reads.

## Status

| | |
|---|---|
| Code | `run.py`, `src/cycle_static_local/` (Kern), `tests/`, `slurm/cycle_static_local.sbatch` |
| Basis | Hauptlauf `results/final_experiment/2026-10-18_17-59-00` |
| Tests | Unit-Tests (`tests/test_core.py`), Mock-Lauf, Smoke-Test mit echter QPU |

### Läufe und welcher für welchen Arm gilt

| Run-Verzeichnis (`results/cycle_static_local/`) | Arme | Status | gilt für |
|---|---|---|---|
| `2026-10-19_15-19-14` (Job 224663, Commit `bf0f6f3`) | alle 4 | fertig, Audit OK | **QA cell, QA edge** |
| neuer SA-Lauf (feste SA-Temperatur) | SA cell, SA edge | geplant | **SA cell, SA edge** |

Der SA-Teil des ersten Laufs wird ersetzt: Dort wählte SA den Temperaturverlauf
automatisch aus den Koeffizienten, und die Zyklus-Terme machten den Start im
CEGAR-Zweig heißer (heißes β im Median ×0,90). Er bleibt als Vergleich
„automatische Temperatur“ erhalten. Grobe Prüfung vorab: In den Runs, deren
Temperatur sich nicht verschob, war der CEGAR-Vorteil genauso groß (SA cell 31 : 3,
SA edge 11 : 0 nur-CEGAR- gegen nur-Kontrolle-Lösungen).

Zum späteren Zusammenführen mit dem Hauptlauf (`final_experiment`): Schlüssel
ist (`instance`, `arm`, `run_index`, `annealing_time_us`) in beiden Experimenten;
jeder Record nennt seinen Basislauf (`base_run`), jeder Trigger die Rohdatei der
Basis-Iteration (`base_raw_file`).

## Design (entschieden 2026-10-19)

| Punkt | Entscheidung |
|---|---|
| Basis | Iteration 1 jedes Runs = gespeicherter SampleSet des Hauptlaufs; QUBO, Embedding, Parameter identisch |
| Umfang | alle gescheiterten Runs (`no_ground_state`) von SA cell/edge und QA cell/edge bei **400 µs** |
| Auslöser | echte Zyklen (`find_genuine_cycles`) in **allen verschiedenen Reads mit der niedrigsten Energie** der vorigen Iteration, dedupliziert |
| CEGAR-Zweig | Basis-QUBO + ein Zyklus-Term pro noch nicht bestraftem Zyklus (P = A, Kaskade M_ros = 2P wie im Hauptlauf), neu samplen |
| Abbruch ohne neuen Zyklus | bringt eine Iteration keinen neuen Zyklus (gar keiner oder nur schon bestrafte), folgt noch genau eine; bringt auch die keinen, endet der CEGAR-Zweig |
| Kontrolle | Basis-QUBO ohne Zyklus-Terme, neu samplen; Iteration i genau dann, wenn CEGAR Iteration i macht; Ende bei der ersten Lösung |
| Iterationen | höchstens **10** pro Run (Iteration 1 eingeschlossen, also bis zu 9 neue) |
| Re-Embedding (QA) | in beiden Zweigen pro Iteration Warmstart vom bisherigen Embedding des Zweigs, Parameter und Seed wie im Hauptlauf |
| Seeds (SA) | `42 + r + 1000(i − 1)`, in beiden Zweigen derselbe Seed pro Iteration |
| Temperatur (SA) | ab 2026-10-20 in beiden Zweigen fest der Standard-`beta_range` des **Basis**-QUBOs (die Kontrolle bleibt dadurch bitgleich zum ersten Lauf) |
| Energien auf dem Basis-QUBO | ab 2026-10-20 pro Iteration gespeichert (`base_energies`: bestes Read, Mittelwert), damit beide Zweige ohne Zyklus-Strafen vergleichbar sind |
| Reads, Sweeps, Chain-Strength | unverändert: QA 1000 Reads, SA 100 Reads × 32.000 Sweeps, `uniform_torque_compensation` auf der Spin-Form |

Iteration 1 wird übernommen, nicht neu gesampelt. QA ist zwar nicht
deterministisch, aber die gespeicherte Iteration 1 ist eine gültige Stichprobe
aus exakt demselben Setup. SA ist ohnehin seed-identisch. Einschränkung: Die
neuen Iterationen laufen mit einer späteren Kalibrierung der QPU als
Iteration 1. Das betrifft CEGAR und Kontrolle gleich.

## Run

```
it = 1: SampleSet des Hauptlaufs (Basis-QUBO)
        Z = echte Zyklen in den Reads mit der niedrigsten Energie
        Z leer -> no_trigger (keine weitere Iteration)
CEGAR:  Q = Basis + H_cycle(Z)
für it = 2 .. 10, solange CEGAR nicht fertig:
    CEGAR:     samplen auf Q
               gültiger Read bei E_min      -> solved
               it = 10                      -> exhausted
               neue Zyklen in den Reads mit der niedrigsten Energie -> Q += H_cycle(neue Zyklen)
               kein neuer Zyklus, zum zweiten Mal in Folge
                   -> no_cycle (gar keiner) bzw. no_new_cycle (nur schon bestrafte)
               kein neuer Zyklus, zum ersten Mal -> weiter mit unverändertem Q
    Kontrolle: (falls noch nicht gelöst) samplen auf dem Basis-QUBO
               gültiger Read bei E_min      -> solved
Kontrolle am Ende ungelöst -> unsolved
QA: CEGAR-QUBO nicht mehr einbettbar -> reembed_failed (die Kontrolle macht diese Iteration nicht)
```

Jede Energie unter E_min, jeder gültige Read ungleich der Referenzlösung und
jede Änderung von E_min durch einen Zyklus-Term ist ein Code-Fehler und bricht
den Lauf ab (wie im Hauptlauf).

## Ausführen

```bash
# auf remote.cip.ifi.lmu.de
cd ~/paper-flowfreeQUBO/slurm && mkdir -p logs
sbatch cycle_static_local.sbatch                          # ganzer Lauf
sbatch cycle_static_local.sbatch --resume=<timestamp>     # nach Abbruch fortsetzen
sbatch cycle_static_local.sbatch --smoke --arms=qa_cell,qa_edge \
       --instances=5x6_normal_v1 --run_indices=0,1,2,3    # kleiner Test mit echter QPU
```

- Lokal ohne QPU: `python experiments/cycle_static_local/run.py --mock-qpu --instances=6x6_normal_v12,5x6_normal_v1 --run_indices=0,1,2`
- Phasen: `env`, `setup` (Basislauf prüfen, Auslöser parallel bestimmen, QPU-Schätzung), `sa` (parallel), `qa` (Runde für Runde: Re-Embedding parallel, QPU-Aufrufe nacheinander), `finalize`.
- `--resume` setzt QA auch mitten in einem Run fort (`iterations_<arm>.jsonl`).
- Budget: bucht im Paper-Budget (`results/qpu_budget_paper.json`), gültig bis 31.10.2026. Abbruch, wenn der schlimmste Fall den Rest übersteigt.
- Exit-Codes: 0 ok, 2 BUG, 3 Datenfehler, 4 Budget, 130 Abbruch.

## Aufwand (Schätzung aus dem Hauptlauf)

| | Auslöser | höchstens | Laufzeit |
|---|---|---|---|
| SA cell | 497 von 581 gescheiterten Runs (bester Read), mehr mit allen Reads niedrigster Energie | 9 × 2 SA-Aufrufe pro Run | einige Stunden auf 12 Kernen |
| SA edge | 164 von 207 | 9 × 2 | |
| QA cell, 400 µs | 180 von 827 | 9 × 2 QPU-Aufrufe pro Run | 2–4 h (Re-Embedding parallel) |
| QA edge, 400 µs | 176 von 744 | 9 × 2 | |

QPU im schlimmsten Fall etwa 61 min, realistisch deutlich weniger, weil viele
Runs vorher lösen oder keinen Zyklus mehr haben.

## Ausgaben

`results/cycle_static_local/<timestamp>/`

| Datei | Inhalt |
|---|---|
| `config.json`, `environment.json`, `base_config.json` | Parameter, Umgebung, Konfiguration des Basislaufs, Hashes der Basis-Records |
| `manifest.json`, `preflight.json`, `hardware_graph.json` | aus dem Basislauf übernommen |
| `triggers_<arm>.jsonl` | pro gescheitertem Basis-Run: Reads mit der niedrigsten Energie, gefundene Zyklen |
| `runs_<arm>.jsonl` | pro gescheitertem Basis-Run ein Record: `no_trigger` oder beide Zweige mit allen Iterationen (Energien, p_gs, Zyklen, QUBO-Größe, QA-Timing, Embedding) |
| `iterations_<arm>.jsonl` | QA: ein Record pro (Run, Zweig, Iteration), für `--resume` |
| `raw/` | jeder SampleSet und jedes QA-Embedding |
| `budget_estimate.json`, `summary.json.gz`, `progress.json`, `log.txt` | Schätzung, Zusammenfassung, Heartbeat, Log |

## Tests

- `tests/test_core.py`: Zeitplan der Zweige, Zyklen in den Reads mit der
  niedrigsten Energie (auch über E_min), Zyklus-Terme lassen E_min unverändert,
  Status (solved, no_cycle, no_new_cycle, exhausted, reembed_failed),
  Wiederaufnahme aus den Records, Auslöser auf echten Daten des Hauptlaufs.
- `tests/check_run.py <run_dir>`: Vollständigkeit, Gleichschritt, Status-Logik,
  alle Kennzahlen aus den Rohdaten neu berechnet (CEGAR-QUBO unabhängig
  nachgebaut), Seeds, Annealing-Zeit, Embedding-Abdeckung. Läuft im
  sbatch-Skript automatisch nach dem Lauf.

## Auswertung (geplant)

Gepaart pro Run: gelöst durch CEGAR gegen gelöst durch die Kontrolle bei
gleicher Zahl von Iterationen, McNemar exakt pro Arm; dazu Iterationen bis zur
Lösung, Zahl der Zyklus-Terme, Wachstum von QUBO und Chains. Das
Auswertungsskript ist noch nicht geschrieben.
