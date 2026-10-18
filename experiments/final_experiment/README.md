# Finales Experiment

Ein einziger, konsistenter Lauf für die Forschungsfragen RQ1–RQ3 des Papers:
**{cell, edge} × {SA, QA}** auf denselben 103 Spielinstanzen, mit denselben QUBOs,
Embeddings und demselben Verifier. QA läuft zusätzlich mit **5 Annealing-Zeiten**.

- **Vollständige Spezifikation** mit allen Entscheidungen: [`SPEC.md`](SPEC.md)
  (früher diese README).
- Code: `run.py` (Ablauf), `dashboard.py` (Live-Ansicht),
  `src/final_experiment/` (Bausteine), `tests/` (Prüfungen), Slurm-Jobs in
  `slurm/`.
- Die Auswertung (Statistik, Tabellen, Plots) ist ein **eigenes Skript** und noch
  nicht geschrieben.

## Status

| | |
|---|---|
| Hauptlauf | gestartet 2026-10-18 17:59, Slurm-Job **224631** auf `krater14` (12 Kerne), Commit `8803aa5` |
| Run-Verzeichnis (Cluster) | `~/paper-flowfreeQUBO/results/final_experiment/2026-10-18_17-59-00` |
| erwartete Dauer | etwa 5–6 h (Embedding ~1 h, SA ~1 h, QA ~3,5–4 h) |
| QPU | geschätzt ~45 min von 50 h (gültig bis 31.10.2026) |

**Während der Hauptlauf läuft, auf dem Cluster KEIN `git pull` machen.** Die
Worker-Prozesse laden den Code zu Beginn jeder Phase neu von der Platte.

## Wichtigste Ergebnisse der Vorbereitung

1. **Auf allen 103 Spielinstanzen hat jedes QUBO genau einen Grundzustand, und
   zwar die Lösung** (SAT-Aufzählung, in beiden Encodings, mit und ohne
   Preprocessing). Zyklen und die Relaxation des Edge-Encodings kommen dort also
   nie vor; CEGAR bleibt als Absicherung aktiv, löst aber nicht aus. Zyklen zeigt
   das eigene Experiment `experiments/cycle_PoC/`.
2. **Fehler gefunden und behoben:** Die Chain-Strength wurde im neuen Code auf der
   Binär-Form des QUBO berechnet und war dadurch **4-mal zu stark**. Korrekt ist
   die Spin-Form, wie sie der Thesis-Code über `FixedEmbeddingComposite`
   verwendet hat. Entdeckt hat das der Äquivalenztest.
3. **Neuer Code = alter Thesis-Code:** SA-Reads, QA-Reads (Mock), QUBO und E_min
   sind bei gleichen Seeds und gleichem Embedding identisch.
4. Smoke-Tests mit echter QPU auf dem Cluster und das Audit aller Kennzahlen gegen
   die Rohdaten sind bestanden, ebenso ein harter Abbruch mitten in QA mit
   anschließendem Resume.

## Parameter

| Parameter | Wert | Begründung |
|---|---|---|
| Instanzen | 103 Spielinstanzen (`data/*/normal/`, ohne Ausschlussliste) | nur echte Level; per SAT eindeutig lösbar, keine Duplikate |
| Cell: A / B / M | 2 / 1 / 4 | Penalty-Tuning der Thesis; M = 4B ist die kleinste exakte Schranke (numerisch geprüft) |
| Edge: A / B | 1 / 1 | Penalty-Tuning; braucht keine Hilfsvariablen |
| Zyklus-Term P / M_ros | P = A, M_ros = 2P | jedes P > 0 ist korrekt, P = A hält die Koeffizienten klein; M_ros ≥ P hält die Kaskade exakt |
| Chain-Strength | `uniform_torque_compensation(bqm.spin)`, Faktor 1,2 (cell) / 1,6 (edge) | QA-Tuning der Thesis, auf der Spin-Form berechnet wie dort |
| Annealing-Zeit (QA) | **20, 50, 100, 200, 400 µs** | bisher nur auf einer Instanz belegt, daher als Faktor gemessen |
| QA-Reads | **1000** pro Aufruf (Thesis: 250) | genaueres p_gs auf harten Instanzen; Einstellungen pro Read unverändert; 0,59 s pro Aufruf < 1 s Limit |
| QA sonst | `Advantage2_system1` fest, `auto_scale=True`, Vorwärts-Annealing, Standard-Schedule, Chain-Breaks per Mehrheitsentscheidung, keine Spin-Reversal-Transforms | Setup der Thesis, D-Wave-Standard |
| SA | **100 Reads** (Thesis: 31) × **32000 Sweeps**, Standard-Temperaturverlauf | SA-Tuning der Thesis (`sa_vs_qa`); mehr Reads nur für die Genauigkeit |
| Runs | 10 pro Arm; bei QA pro Annealing-Zeit | Statistik pro Instanz, gepaart |
| CEGAR | höchstens 5 Iterationen, Zyklus-Term nur bei Reads mit E = E_min | Absicherung; greift auf dem Benchmark nicht |
| Toleranz für E_min | 10⁻⁶ | Energien sind ganzzahlig |
| Preprocessing | die 3 Thesis-Filter | sound, verkleinert das QUBO |
| Embedding | minorminer, Seeds 0–4, `tries` 20, `chainlength_patience` 30, Timeout 100 s; bestes nach max. Chain → Streuung → Qubits | QA-Qualität hängt an der Chain-Länge; ein Embedding für alle Runs und Zeiten |
| Seeds | SA: `42 + r + 1000·(Iteration − 1)`; Embedding: 0–4; QA ist nicht seedbar | reproduzierbar |
| QA-Reihenfolge | Instanzen reihum über die L-Strata; pro Instanz alle Zeiten, je erst cell, dann edge | ein Abbruch hinterlässt gepaarte, repräsentative Daten |
| Budget | 50 h bis einschl. 31.10.2026; Abbruch, wenn 1,5 × Schätzung > Rest | Vertrag mit D-Wave |
| Fehler | 4 Versuche mit Backoff 10/20/40 s, danach Status `error` (wird beim Resume neu gerechnet) | Netzwerkfehler sollen den Lauf nicht kippen |
| Rechner | CIP-Slurm, Partition `All`, 12 Kerne, Limit 2 Tage | Pausieren bei lokaler Anmeldung trifft nur die Wall-Zeit |

**Festgelegt für die Auswertung (vor dem Lauf):**
- Hauptmetriken sind p_gs pro Read und TTS99. Die Erfolgsrate ist nur bei
  cell vs. edge unter QA primär.
- Für jeden Vergleich mit QA nutzt jedes Encoding die Annealing-Zeit mit der
  **niedrigsten Median-TTS99 (QPU-Zeit)** über alle Instanzen. Alle 5 Zeiten
  werden zusätzlich berichtet.
- Eine nicht einbettbare Instanz zählt primär als „nicht gelöst“; sekundär
  wird nur auf beidseitig einbettbaren Instanzen ausgewertet.
- Alles wird zusätzlich pro Härte-Stratum (L) und pro Gittergröße berichtet.

## Pipeline

```
Laptop ──git push──▶ GitHub ──git pull──▶ CIP-Cluster: sbatch slurm/final_main.sbatch
  env        Token, Solver, Paketversionen, Git-Stand                Sekunden
  dataset    103 Instanzen: Validierung, SAT, Eindeutigkeit,
             Features, Duplikate; friert data/benchmark_v1.json ein   ~5 min
  preflight  Korrektheits-Gates + SAT-Census der Grundzustände;
             jeder Verstoß ist ein BUG und stoppt alles               ~5 min
  embed      206 Embeddings (bestes aus 5 Seeds), gecacht             ~1 h
  estimate   QPU-Schätzung, Prüfung der Solver-Grenzen, Budget         Sekunden
  sa         2060 SA-Runs, parallel (1 Thread pro Prozess)            ~1 h
  qa         ~7750 QA-Aufrufe, nacheinander                           ~3,5–4 h
  finalize   summary.json.gz (alles zusammengeführt, keine Statistik)
Laptop ◀──scp── Ergebnisse: kleine Dateien in Git, Rohdaten als 2. Kopie
```

Ein Run: Sample-Aufruf → alle Reads bei E_min werden dekodiert und verifiziert →
gültig = gelöst. Sonst, falls echte Zyklen gefunden werden, kommt ein Zyklus-Term
hinzu und es folgt die nächste Iteration (höchstens 5). Gibt es keinen Read bei
E_min, ist der Run gescheitert; einen Retry innerhalb des Runs gibt es nicht.

## Ausführen

```bash
# auf remote.cip.ifi.lmu.de
cd ~/paper-flowfreeQUBO/slurm && mkdir -p logs
sbatch final_main.sbatch                          # Hauptlauf
sbatch final_main.sbatch --resume=<timestamp>     # nach Abbruch fortsetzen
sbatch final_smoke.sbatch [--mock-qpu]            # Smoke-Test (5 Instanzen, 1 Run)
squeue -u $USER;  tail -f logs/ff-final-main_<job>.out
```

- **Dashboard** (läuft auf dem Laptop, liest per SSH, auf dem Cluster wird nichts
  gestartet):
  `…\.venv\Scripts\python.exe experiments/final_experiment/dashboard.py --remote=cip --latest --mode=main`,
  dann `http://127.0.0.1:5000` öffnen.
- **Token:** nur über die Umgebungsvariable `DWAVE_API_TOKEN`. Das Jobskript liest
  ihn aus `~/.dwave_token` (Rechte 600) und gibt ihn nie aus.
- **Budget:** `results/qpu_budget_paper.json` auf dem Cluster. Nach dem 31.10.
  wird jeder QPU-Aufruf verweigert.
- **Mock-Modus** (`--mock-qpu`): ersetzt die QPU durch einen Simulator; nur zum
  Testen, nie für das Paper.
- Exit-Codes: 0 ok, 2 BUG, 3 Datenfehler, 4 Budget, 130 Abbruch.

## Ausgaben

`results/final_experiment/<timestamp>/`

| Datei | Inhalt | Git |
|---|---|---|
| `config.json` | alle Parameter, Seeds, Ausschlussliste, QA-Reihenfolge | ✓ |
| `environment.json` | Rechner, Paketversionen, Git-Commit, Solver mit Properties | ✓ |
| `manifest.json` | alle Instanz-Features (L, N, k, QUBO-Größen, SAT-Aufwand, Embedding) | ✓ |
| `preflight.json` | E_min, BQM-Hash, Grundzustands-Census pro Instanz und Encoding | ✓ |
| `budget_estimate.json`, `embedding_stats.jsonl` | QPU-Schätzung; alle Embedding-Versuche pro Seed | ✓ |
| `runs_<arm>.jsonl` | ein Record pro Run: jede Iteration mit Energien, p_gs, Grundzustandsklassen, Zyklen, Chain-Strength, Chain-Breaks, D-Wave-Timing, `problem_id`, CPU- und Wall-Zeit | ✓ |
| `summary.json.gz` | alles zusammengeführt (kompakt, ~5 MB) | ✓ |
| `raw/`, `qubos/`, `embeddings/` | jedes SampleSet vollständig, die QUBOs, die Embeddings | ✗, nur Cluster + Laptop |
| `progress.json`, `log.txt` | Heartbeat fürs Dashboard, vollständiges Log | ✓ |

## Tests (`tests/`)

- `equivalence_old_vs_new.py`: alter Thesis-Code (`cegar_sa`,
  `qa.sampling.solve_run_penalty`, `build_bqm_fixed`) gegen neuen Code bei gleichen
  Seeds und gleichem Embedding. Erwartet: identische Energien aller Reads.
- `audit_run.py <run_dir>`: rechnet jede gespeicherte Kennzahl aus Iteration 1 aus
  den Rohdaten neu nach (Energien, Reads bei E_min, gültige Reads, Seeds,
  Chain-Strength, Annealing-Zeit) und prüft die Vollständigkeit. **Nach dem
  Hauptlauf ausführen.**

## Bewusste Unterschiede zu den Thesis-Experimenten

`qa_solver`, `sa_solver`, `limitations_edge`, `cell_vs_edge_qa`, `sa_vs_qa`:
- Token nur aus der Umgebungsvariable, nicht aus `.env`.
- Echte Zyklen-Erkennung (`find_genuine_cycles`) statt der alten, die auch
  Bruchstücke meldet; ausgewertet werden **alle** Reads bei E_min statt nur des
  besten.
- Ausschlussliste statt aller Dateien in `normal/`.
- Embedding: `chainlength_patience` 30 statt 10, Timeout 100 s.
- Annealing-Zeit als Faktor statt fester 200/400 µs.
- 1000 statt 250 QA-Reads und 100 statt 31 SA-Reads.
- SA-Seed in Iteration 1: `42 + r` statt `42 + r + 1`.
- Einzelne Reads (`answer_mode="raw"`) statt aggregierter; physikalisch gleich.
- Eigenes Paper-Budget statt des Thesis-Trackers.

## Nächste Schritte

1. Nach dem Lauf: Ergebnisse per `scp` auf den Laptop holen, `audit_run.py`
   ausführen, kleine Dateien committen.
2. Auswertungsskript schreiben (Regeln oben bzw. `SPEC.md` Abschnitt 17).
3. Zyklus-PoC (`experiments/cycle_PoC/`) für Edge und QA vervollständigen.
