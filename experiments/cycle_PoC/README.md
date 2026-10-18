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

Einschraenkung: M0 zaehlt bisher genau den einen 2x2-Zyklus dieser Instanz
(Zellen (3,3), (3,4), (4,4), (4,3), Farbe 0), nicht jede Zyklus-Meldung des
Verifiers. Fuer den finalen Nachweis wird M0 ueber die Zyklus-Kategorie des
Verifiers auf allen Reads gezaehlt.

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
| **M0** | **Anteil Reads mit Zyklus-Verletzung** | **Beseitigt CEGAR die Zyklen? (Hauptmetrik)** |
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
- Ausstehend: dieselbe Kontrollmessung fuer edge und fuer QA.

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
    sample (SA 31 Reads / QA 250 Reads)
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
- **"Ohne CEGAR" = Iteration 1 desselben Runs** (gepaart, ohne Zusatzkosten).
  Zusaetzlich gespeichert: ob der einzelne beste Read gueltig war
  (Thesis-Semantik `sampleset.first`; bei gleicher Energie haengt das von der
  Reihenfolge ab).
- BUG-Abbruch (Code-Fehler, Lauf stoppt, bisherige Runs werden gespeichert):
  Energie < E_min; Cell-Read bei E_min mit einer anderen Verletzung als einem
  Zyklus; Edge-Read bei E_min mit Coverage-/Endpunkt-Verletzung.

## Parameter (wie final_experiment)

| | A | B | M | P | cs | SA | QA |
|---|---|---|---|---|---|---|---|
| cell | 2 | 1 | 4 | 2 | 1.2 | 31 Reads x 32000 Sweeps | 250 Reads, 400 us |
| edge | 1 | 1 | - | 1 | 1.6 | 31 Reads x 32000 Sweeps | 250 Reads, 400 us |

10 Runs pro Arm, `cycle_max_iter = 5`, SA-Seed `42 + r + 1000(it-1)`,
QA: `Advantage2_system1`, bestes Embedding aus Seeds 0-4, Re-Embedding mit
Warmstart (`embed_warm`), QPU-Verbrauch im Budget-Tracker.

## Aufruf

```bash
python experiments/cycle_PoC/run.py --qubo=cell --solver=sa
python experiments/cycle_PoC/run.py --qubo=edge --solver=sa
python experiments/cycle_PoC/run.py --qubo=cell --solver=qa   # braucht DWAVE_API_TOKEN
python experiments/cycle_PoC/run.py --qubo=edge --solver=qa

# Overrides wie in sa_solver/qa_solver:
python experiments/cycle_PoC/run.py --qubo=cell --solver=sa --sa_reads=300 --num_runs=3
```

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

Nur die Summary, keine Analyse. Die Auswertung kommt separat.

## Erste Tests (2026-10-15, cell / SA)

| Reads | Runs | It. 1 bei E_min | CEGAR ausgeloest | geloest |
|---|---|---|---|---|
| 31 (Default) | 10 | 3/10 erreichen E_min, nur Zyklus-Reads | 3/10 | 0/10 (nach dem Term erreicht SA E_min nicht mehr) |
| 300 | 3 | 3/3; Reads bei E_min: 13 mit Zyklus, 5 gueltig | 1/3 | 3/3 (Run 2: It. 1 nur Zyklus, It. 2 nur gueltig) |

Beobachtung: Der Zyklus wird etwa 2,6-mal haeufiger gesampelt als die Loesung.
Bei 31 Reads findet SA die gueltige Loesung nie.

## Offen

- M0 ueber die volle Zyklus-Kategorie des Verifiers auf allen Reads zaehlen
  (bisher nur der bekannte 2x2-Zyklus) und dieselbe Messung fuer edge und QA.
- Read-Budget fuer den PoC: 31 Reads (wie Hauptlauf) zeigen zwar den Zyklus,
  loesen aber nie; 300 Reads zeigen die ganze CEGAR-Wirkung.
- Edge und QA sind implementiert, aber noch nicht getestet.
