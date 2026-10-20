# Zyklus-PoC (RQ4)

Proof of Concept fuer die Zyklusbehandlung (CEGAR) auf **einer** Instanz:
`data/6x5/normal/v1.py` (selbst erstellt, Zyklus-Demonstration).

Ziel: zeigen, dass ein Zyklus auf derselben Energie liegt wie die Loesung (das
QUBO kann beide nicht unterscheiden) und dass der Zyklus-Term das behebt.

## Wichtigstes Ergebnis: CEGAR beseitigt die Zyklus-Verletzungen signifikant

**Die CEGAR-Methode fuehrt auf dieser Instanz statistisch signifikant zu
besseren Ergebnissen: Der Zyklus-Term beseitigt die Zyklus-Verletzungen.**
Das muss das Experiment zeigen (Hauptmetrik M0).

| Metrik (cell / SA, 32000 Sweeps) | ohne Term | mit Zyklus-Term (P = 2) | Fisher p (einseitig) |
|---|---|---|---|
| **M0:** Reads, die den Zyklus enthalten, egal bei welcher Energie (je 1000 Reads) | 257 (25.7 %) | 31 (3.1 %) | **3.0e-52** |
| Reads mit Zyklus bei E_min (je 2000 Reads) | 34 (1.7 %) | 0 (0 %) | **5.1e-11** |

Mit P = 8 enthielt kein einziger von 1000 Reads mehr den Zyklus.

**Definition von M0 (festgelegt 2026-10-18):** Anteil aller Reads (beliebige
Energie), die einen der **verbotenen** Zyklen enthalten, also genau das, was der
Zyklus-Term verbietet. Zur Information zaehlt `control.py` zusaetzlich:
- Reads mit **irgendeinem** echten Zyklus: Der Effekt ist kleiner (Test, cell/SA:
  130 -> 89 von 200), weil Reads oberhalb von E_min oft andere Zyklen an anderen
  Stellen haben, die der Term gar nicht betrifft.
- Reads mit **Zyklus-Meldung des Verifiers**: als Metrik ungeeignet, weil sie auch
  abgetrennte Bruchstuecke zaehlt (fast jeder nicht gueltige Read, 199 von 200).

### Testaufbau

Stoergroesse: Ein CEGAR-Run hat einen zusaetzlichen Sample-Aufruf. Ein Vorteil
zaehlt deshalb nur, wenn er auch gegenueber **erneutem Sampeln ohne Term**
besteht. Neu sampeln ohne Term zieht wieder aus dem Basis-QUBO. Der Vergleich
ist also Basis-QUBO gegen QUBO mit Zyklus-Term, bei gleicher Read-Zahl und mit
verschiedenen Seeds.

Test: einseitiger exakter Test nach Fisher auf Read-Ebene (SA-Reads sind
unabhaengig), alpha = 0.05.

| # | Metrik | Bedeutung |
|---|---|---|
| **M0** | **Anteil Reads mit einem verbotenen Zyklus (beliebige Energie)** | **Beseitigt CEGAR die Zyklen? (Hauptmetrik)** |
| M1 | Anteil Reads, die die gueltige Loesung treffen | Findet der Solver die Loesung haeufiger? |
| M2 | Anteil gueltiger Reads unter allen Reads bei E_min | Ist ein erreichter Grundzustand auch eine Loesung? |

Kein Train/Test-Split noetig: Es wird nichts angepasst oder getunt, nur eine
feste Methode verglichen. Noetig sind unabhaengige Reads (verschiedene Seeds)
und ein vorher festgelegter Test.

### Nebenmetriken M1/M2 (2026-10-15, cell / SA, je 2000 Reads x 32000 Sweeps)

| | ohne Term (Basis) | mit Zyklus-Term | Fisher p (einseitig) |
|---|---|---|---|
| Reads mit gueltiger Loesung (M1) | 13 / 2000 = 0.65 % | 12 / 2000 = 0.60 % | 0.655, **nicht signifikant** |
| Reads mit Zyklus bei E_min | 34 | 0 | |
| gueltig unter den E_min-Reads (M2) | 13 / 47 = 28 % | 12 / 12 = 100 % | 4.7e-6, **signifikant** |
| P(Aufruf mit 31 Reads enthaelt die Loesung) | 18.3 % | 17.0 % | |
| P(Aufruf mit 300 Reads enthaelt die Loesung) | 85.9 % | 83.6 % | |

Ergebnis bisher:
- **M2 ist signifikant:** Mit dem Term ist jeder Read bei E_min eine gueltige
  Loesung. Ohne Term sind 72 % der Reads bei E_min ein Zyklus. CEGAR macht
  "Grundzustand erreicht" zu "Loesung gefunden".
- **M1 ist nicht signifikant:** Der Term verbietet nur den Zyklus. Die Reads,
  die vorher im Zyklus landeten, landen danach oberhalb von E_min, nicht in der
  Loesung. Wenn ohnehin alle Reads verifiziert werden, wirkt eine
  CEGAR-Iteration fuer SA hier also wie ein erneuter Sample-Aufruf.
  Grund: Der Zyklus ist nicht der Hauptgrund fuer das Scheitern von SA. Die
  meisten Reads haengen in anderen lokalen Minima bei -56, -54 und -52
  (je 1000 Reads: ohne Term 290 bei -56, mit Term 188). Auch P = 8 erhoeht M1
  nicht (3 / 1000).
- Diese Zahlen stammen aus Vorab-Messungen (Skripte im Scratchpad, 31 Reads pro
  Batch). Die endgueltige Messung macht `control.py` (siehe unten).

## Warum diese Instanz

SAT-Aufzaehlung aller Grundzustaende (alle Penalty-Terme = 0, mit Preprocessing):

| Encoding | gueltig | mit Zyklus | relaxiert |
|---|---|---|---|
| cell | 1 | 1 | 0 |
| edge | 1 | 4 | 4 |

Auf allen 103 Spielinstanzen des Benchmarks ist dagegen die Loesung der einzige
Grundzustand. Zyklen kommen dort nie vor, deshalb dieses eigene Experiment.

## Ablauf pro Run (korrigierte CEGAR-Schleife, wie final_experiment/SPEC.md Abschnitt 7)

```
fuer it = 1 .. cycle_max_iter:
    sample (SA 100 Reads / QA 1000 Reads, wie im Hauptlauf)
    Grundzustands-Reads = alle Reads mit E <= E_min + 1e-6
    keiner                       -> no_ground_state (Run scheitert)
    einer davon gueltig          -> solved
    sonst echte Zyklen gefunden  -> pro Zyklus ein H_cycle-Term, naechste Iteration
    sonst                        -> ground_state_invalid_no_cycle
nach cycle_max_iter Iterationen  -> cegar_exhausted
```

- Echte Zyklen: `src/qubo/cycles.py::find_genuine_cycles`. Gemeldet wird nur eine
  geschlossene Schleife ohne Terminal; Fragmente, Pfade und Einzelzellen nie.
  Edge sucht auf den aktiven Kanten, nicht auf dem dekodierten Board.
- Zyklus-Term: `add_cycle_penalty` (Rosenberg-Kaskade, P = A, M_ros = 2P).
- Relaxierte Reads (Edge, Pfad beruehrt sich selbst) gelten als ungueltig und
  werden gezaehlt. Sie loesen keinen Term aus.
- **Kontrolle pro Run (seit 2026-10-20):** Iteration 1 ist derselbe Aufruf;
  danach macht die Kontrolle jede Iteration, die CEGAR macht, auf dem
  Basis-QUBO ohne Zyklus-Terme (SA: gleicher Seed, QA: Warmstart-Re-Embedding),
  bis sie selbst geloest hat. Gezaehlt und per exaktem McNemar-Test verglichen:
  - **Antwort gueltig:** CEGAR = geloest; Kontrolle = der Read mit der
    niedrigsten Energie ueber ihre Iterationen ist gueltig (reines QUBO-Loesen,
    `sampleset.first`, bei Gleichstand die frueheste Iteration)
  - **Gueltiger Read gefunden:** Kontrolle hat in irgendeiner Iteration einen
    gueltigen Read bei E_min (Verifizieren + Neu-Sampeln ohne Terme)
  Erste Tests (6 Runs): Bei Edge kommt der Vorsprung bei "Antwort gueltig"
  allein vom Verifizieren (CEGAR fuegte keinen Term hinzu); bei Cell findet die
  Kontrolle oefter einen gueltigen Read, weil SA nach dem Term E_min seltener
  erreicht und die Schleife dann mit `no_ground_state` endet. Die CEGAR-Regel
  bleibt trotzdem so (entschieden 2026-10-20).
- Zusaetzlich gespeichert: Iteration 1 allein (`success_without_cegar`,
  `best_read_valid_without_cegar`).
- BUG-Abbruch (Code-Fehler, Lauf stoppt, bisherige Runs werden gespeichert):
  Energie < E_min; Cell-Read bei E_min mit einer anderen Verletzung als einem
  Zyklus; Edge-Read bei E_min mit Coverage-/Endpunkt-Verletzung.

## Parameter (wie final_experiment)

| | A | B | M | P | cs | SA | QA |
|---|---|---|---|---|---|---|---|
| cell | 2 | 1 | 4 | 2 | 1.2 | 100 Reads x 32000 Sweeps | 1000 Reads, 400 us |
| edge | 1 | 1 | - | 1 | 1.6 | 100 Reads x 32000 Sweeps | 1000 Reads, 400 us |

100 Runs pro Arm (seit 2026-10-20, vorher 10), `cycle_max_iter = 5`, SA-Seed `42 + r + 1000(it-1)`,
QA: `Advantage2_system1`, Chain-Strength auf der Spin-Form, bestes Embedding aus
Seeds 0-4 (max. Chain -> Streuung -> Qubits), Re-Embedding mit Warmstart wie im
Hauptlauf (`final_experiment.embed.reembed_warm`), QPU-Verbrauch im
Paper-Budget (50 h bis 31.10.). Die Annealing-Zeit ist fest 400 us
(`--annealing_time_us=T` aendert sie).

## Kontrollmessung (`control.py`, Hauptergebnis)

Basis-QUBO gegen QUBO mit **allen** Zyklus-Termen, also dem Endzustand einer
konvergierten CEGAR-Schleife. Verboten werden alle echten Zyklen aller
Zyklus-Grundzustaende aus der SAT-Aufzaehlung (cell: 1 Zyklus, edge: 4).
Beide QUBOs bekommen gleich viele Reads, abwechselnd in Batches (SA: Seeds
5000 + b bzw. 6000 + b; QA: je ein QPU-Aufruf). Gespeichert werden nur Zaehler
(M0, M1, M2, Reads bei E_min nach Klasse) pro Batch und gesamt; die Statistik
(Fisher-Test) kommt in die Auswertung.

| | Default |
|---|---|
| SA | 2000 Reads pro QUBO in Batches zu 100 |
| QA | 10000 Reads pro QUBO in Aufrufen zu 1000, 400 us (QPU etwa 2 x 6 s) |

## Aufruf

```bash
python experiments/cycle_PoC/run.py --qubo=cell --solver=sa
python experiments/cycle_PoC/run.py --qubo=edge --solver=sa
python experiments/cycle_PoC/run.py --qubo=cell --solver=qa   # braucht DWAVE_API_TOKEN
python experiments/cycle_PoC/run.py --qubo=edge --solver=qa

# Overrides wie in sa_solver/qa_solver:
python experiments/cycle_PoC/run.py --qubo=cell --solver=sa --sa_reads=300 --num_runs=3

# Kontrollmessung (Hauptergebnis), je Encoding und Solver:
python experiments/cycle_PoC/control.py --qubo=cell --solver=sa
python experiments/cycle_PoC/control.py --qubo=edge --solver=sa
python experiments/cycle_PoC/control.py --qubo=cell --solver=qa     # QPU
python experiments/cycle_PoC/control.py --qubo=edge --solver=qa     # QPU

# Testen ohne QPU (Simulator, kein Budget): --mock-qpu an run.py/control.py
```

**QA-Teile erst nach dem Hauptlauf starten:** Beide Experimente buchen in
dieselbe Budget-Datei (`results/qpu_budget_paper.json`), und waehrend der
Hauptlauf laeuft, wird auf dem Cluster kein neuer Code gezogen.

Der Token kommt **nur** aus der Umgebungsvariable (PowerShell:
`$env:DWAVE_API_TOKEN = "..."`), keine `.env`.

## Output

```
results/cycle_PoC/<size>/<instance>/<encoding>_<solver>/<timestamp>/
  summary.json   Parameter, E_min, pro Run jede Iteration:
                 Grundzustands-Reads (gueltig/Zyklus/relaxiert, per num_occurrences),
                 hinzugefuegte Zyklus-Terme (Farbe, r, Zellen, Aux), QUBO-Groesse,
                 QA: QPU-Zeit, Chain-Breaks, Embedding; plus einfache Zaehler
```

```
results/cycle_PoC/<size>/<instance>/control_<encoding>_<solver>/<timestamp>/
  summary.json   verbotene Zyklen, QUBO-Groessen, Embeddings (QA), Zaehler
                 M0/M1/M2 pro Batch und gesamt
```

Nur die Summaries, keine Analyse. Die Auswertung kommt separat.

## Erste Tests (2026-10-15, cell / SA)

| Reads | Runs | It. 1 bei E_min | CEGAR ausgeloest | geloest |
|---|---|---|---|---|
| 31 (Default) | 10 | 3/10 erreichen E_min, nur Zyklus-Reads | 3/10 | 0/10 (nach dem Term erreicht SA E_min nicht mehr) |
| 300 | 3 | 3/3; Reads bei E_min: 13 mit Zyklus, 5 gueltig | 1/3 | 3/3 (Run 2: It. 1 nur Zyklus, It. 2 nur gueltig) |

Beobachtung: Der Zyklus wird etwa 2,6-mal haeufiger gesampelt als die Loesung.
Bei 31 Reads findet SA die gueltige Loesung nie.

## Stand (2026-10-18)

- `run.py` und `control.py` sind fuer cell/edge x SA/QA implementiert und
  getestet: SA echt, QA im Mock-Modus (die Mock-Ergebnisse sind bedeutungslos,
  sie pruefen nur den Code). Test `control.py` cell/SA mit 200 Reads: verbotener
  Zyklus ohne Term 49, mit Term 3.
- Offen: die endgueltigen Laeufe (SA sofort moeglich, QA nach dem Hauptlauf) und
  die Auswertung.
