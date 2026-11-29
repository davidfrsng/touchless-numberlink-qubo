# Auswertung auf dem Datensatz

## CEGAR gegen Kontrolle (Instanzen gepaart)

Varianten: cascade = Rosenberg-Kaskade (Paper, `cegar_vs_control/`), log = logarithmischer Zyklus-Term (`cegar_log_vs_control/`), log_allcolors = log-Term, jeder Zyklus in allen Farben (`cegar_log_allcolors_vs_control/`); gemeinsamer Plot in `cegar_variants/`.

| Variante | Arm | Instanzen | Runs | Zyklen bester Read C / K | p | Erfolgsrate C / K | p | ARPD C / K [%] | p | TTS beide endlich: C schneller / langsamer, p | nur C / nur K endlich, p |
|---|---|---|---|---|---|---|---|---|---|---|---|
| cascade | SA cell | 69 | 555 | 1.43 / 1.64 | 1.8e-04 | 0.457 / 0.387 | 4.1e-04 | 2.69 / 2.91 | 0.073 | 27 / 10 (n=37), 0.002 | 9 / 0, 0.004 |
| cascade | SA edge | 33 | 201 | 0.24 / 0.22 | 0.406 | 0.694 / 0.740 | 0.055 | 0.32 / 0.26 | 0.095 | 7 / 20 (n=27), 9.2e-04 | 0 / 1, 1.000 |
| log | SA cell | 69 | 555 | 1.45 / 1.64 | 4.5e-04 | 0.441 / 0.387 | 0.005 | 2.83 / 2.91 | 0.823 | 22 / 15 (n=37), 0.068 | 5 / 0, 0.062 |
| log | SA edge | 33 | 201 | 0.22 / 0.22 | 0.707 | 0.676 / 0.740 | 0.055 | 0.35 / 0.26 | 0.064 | 9 / 19 (n=28), 0.007 | 1 / 0, 1.000 |
| log_allcolors | SA edge | 33 | 201 | 0.34 / 0.22 | 4.9e-04 | 0.421 / 0.740 | 9.0e-05 | 0.57 / 0.26 | 1.3e-05 | 6 / 16 (n=22), 9.4e-04 | 1 / 6, 0.125 |

Zyklen im Read niedrigster Energie, letzte Iteration, ungeloeste Runs (Figure 6 rechts): je Instanz gemittelt, gepaart ueber die Instanzen mit ungeloesten Runs in beiden Zweigen (Wilcoxon, zweiseitig).

| Variante | Arm | Instanzen | Zyklen C / K | C weniger / mehr / gleich | p |
|---|---|---|---|---|---|
| cascade | SA cell | 47 | 0.79 / 2.74 | 45 / 0 / 2 | 5.2e-09 |
| cascade | SA edge | 13 | 1.14 / 2.41 | 11 / 2 / 0 | 0.002 |
| log | SA cell | 48 | 0.85 / 2.67 | 44 / 2 / 2 | 8.5e-09 |
| log | SA edge | 14 | 0.98 / 2.31 | 14 / 0 / 0 | 9.5e-04 |
| log_allcolors | SA edge | 14 | 0.32 / 2.31 | 14 / 0 / 0 | 9.7e-04 |

Unterschied der Gewinne zwischen den Encodings (Erfolgsrate CEGAR - Kontrolle, cell minus edge, in Prozentpunkten): gepaart ueber die Instanzen, die in beiden Encodings vorkommen; 95-%-Bootstrap-Intervall (20000 Resamples, Seed 0).

| Variante | Solver | Instanzen | cell - edge [Punkte] | 95-%-Intervall | cell groesser / edge groesser / gleich |
|---|---|---|---|---|---|
| cascade | SA | 33 | +10.6 | [5.4, 16.1] | 16 / 3 / 14 |
| log | SA | 33 | +11.7 | [4.5, 19.4] | 13 / 4 / 16 |

Plots (90): `<variante>/<arm>/1_zyklen.png`, `2_erfolgsrate.png`, `3_arpd.png`, `4_tts99.png`, `5_erfolgsrate_vs_iteration.png`, `6_zyklen_vs_iteration.png`, `7_verletzungen_vs_iteration.png`; `cegar_variants/erfolgsrate_vs_iteration_<arm>.png`

## RQ1-RQ3 und Preprocessing

Plots und Tabellen (Markdown, CSV, LaTeX) in `RQ1/`, `RQ2/`, `limitations/` und `preprocessing/`; die vorab festgelegten Tests sind dort identisch zu src/final_experiment/analyze.py (siehe Pruefungen).

## Pruefungen

| Pruefung | Ergebnis |
|---|---|
| CEGAR, SA cell cegar: Erfolgsrate = cycle_instance_arm | ok |
| CEGAR, SA cell cegar: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| CEGAR, SA cell cegar: TTS99 = cycle_instance_arm | ok |
| CEGAR, SA cell control: Erfolgsrate = cycle_instance_arm | ok |
| CEGAR, SA cell control: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| CEGAR, SA cell control: TTS99 = cycle_instance_arm | ok |
| CEGAR, SA edge cegar: Erfolgsrate = cycle_instance_arm | ok |
| CEGAR, SA edge cegar: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| CEGAR, SA edge cegar: TTS99 = cycle_instance_arm | ok |
| CEGAR, SA edge control: Erfolgsrate = cycle_instance_arm | ok |
| CEGAR, SA edge control: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| CEGAR, SA edge control: TTS99 = cycle_instance_arm | ok |
| CEGAR, SA cell cegar: Erfolgsrate = Original-Records (2026-11-14_16-03-10_job228753) | ok |
| CEGAR, SA cell control: Erfolgsrate = Original-Records (2026-11-14_16-03-10_job228753) | ok |
| CEGAR, SA edge cegar: Erfolgsrate = Original-Records (2026-11-14_16-03-10_job228754) | ok |
| CEGAR, SA edge control: Erfolgsrate = Original-Records (2026-11-14_16-03-10_job228754) | ok |
| CEGAR: beste Reads (1512): Basis-Energie aus dem Bitstring neu berechnet | ok |
| CEGAR: beste Reads (1512): echte Zyklen aus dem Bitstring neu berechnet | ok |
| CEGAR: best_* einer Iteration = Read mit der niedrigsten Energie auf dem gesampelten QUBO (best_energy = energies_min) | ok |
| CEGAR, SA cell cegar: Iterationskurven bei Iteration 10 = Erfolgsrate, Zyklen und ARPD bester Read (Mittel ueber die Instanzen) | ok |
| CEGAR, SA cell control: Iterationskurven bei Iteration 10 = Erfolgsrate, Zyklen und ARPD bester Read (Mittel ueber die Instanzen) | ok |
| CEGAR, SA cell cegar: TTS99 bei Budget 10 = TTS99 pro Instanz (Plot 4) | ok |
| CEGAR, SA cell control: TTS99 bei Budget 10 = TTS99 pro Instanz (Plot 4) | ok |
| CEGAR, SA cell: Kontrolle ohne Zyklus-Terme (QUBO = Basis-QUBO, nichts aufgenommen) | ok |
| CEGAR, SA edge cegar: Iterationskurven bei Iteration 10 = Erfolgsrate, Zyklen und ARPD bester Read (Mittel ueber die Instanzen) | ok |
| CEGAR, SA edge control: Iterationskurven bei Iteration 10 = Erfolgsrate, Zyklen und ARPD bester Read (Mittel ueber die Instanzen) | ok |
| CEGAR, SA edge cegar: TTS99 bei Budget 10 = TTS99 pro Instanz (Plot 4) | ok |
| CEGAR, SA edge control: TTS99 bei Budget 10 = TTS99 pro Instanz (Plot 4) | ok |
| CEGAR, SA edge: Kontrolle ohne Zyklus-Terme (QUBO = Basis-QUBO, nichts aufgenommen) | ok |
| CEGAR log, SA cell cegar: Erfolgsrate = cycle_instance_arm | ok |
| CEGAR log, SA cell cegar: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| CEGAR log, SA cell cegar: TTS99 = cycle_instance_arm | ok |
| CEGAR log, SA cell control: Erfolgsrate = cycle_instance_arm | ok |
| CEGAR log, SA cell control: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| CEGAR log, SA cell control: TTS99 = cycle_instance_arm | ok |
| CEGAR log, SA edge cegar: Erfolgsrate = cycle_instance_arm | ok |
| CEGAR log, SA edge cegar: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| CEGAR log, SA edge cegar: TTS99 = cycle_instance_arm | ok |
| CEGAR log, SA edge control: Erfolgsrate = cycle_instance_arm | ok |
| CEGAR log, SA edge control: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| CEGAR log, SA edge control: TTS99 = cycle_instance_arm | ok |
| CEGAR log, SA cell cegar: Erfolgsrate = Original-Records (2026-11-15_13-03-57_job228885) | ok |
| CEGAR log, SA cell control: Erfolgsrate = Original-Records (2026-11-15_13-03-57_job228885) | ok |
| CEGAR log, SA edge cegar: Erfolgsrate = Original-Records (2026-11-15_13-07-26_job228884) | ok |
| CEGAR log, SA edge control: Erfolgsrate = Original-Records (2026-11-15_13-07-26_job228884) | ok |
| CEGAR log: beste Reads (1512): Basis-Energie aus dem Bitstring neu berechnet | ok |
| CEGAR log: beste Reads (1512): echte Zyklen aus dem Bitstring neu berechnet | ok |
| CEGAR log: best_* einer Iteration = Read mit der niedrigsten Energie auf dem gesampelten QUBO (best_energy = energies_min) | ok |
| CEGAR log, SA cell cegar: Iterationskurven bei Iteration 10 = Erfolgsrate, Zyklen und ARPD bester Read (Mittel ueber die Instanzen) | ok |
| CEGAR log, SA cell control: Iterationskurven bei Iteration 10 = Erfolgsrate, Zyklen und ARPD bester Read (Mittel ueber die Instanzen) | ok |
| CEGAR log, SA cell cegar: TTS99 bei Budget 10 = TTS99 pro Instanz (Plot 4) | ok |
| CEGAR log, SA cell control: TTS99 bei Budget 10 = TTS99 pro Instanz (Plot 4) | ok |
| CEGAR log, SA cell: Kontrolle ohne Zyklus-Terme (QUBO = Basis-QUBO, nichts aufgenommen) | ok |
| CEGAR log, SA edge cegar: Iterationskurven bei Iteration 10 = Erfolgsrate, Zyklen und ARPD bester Read (Mittel ueber die Instanzen) | ok |
| CEGAR log, SA edge control: Iterationskurven bei Iteration 10 = Erfolgsrate, Zyklen und ARPD bester Read (Mittel ueber die Instanzen) | ok |
| CEGAR log, SA edge cegar: TTS99 bei Budget 10 = TTS99 pro Instanz (Plot 4) | ok |
| CEGAR log, SA edge control: TTS99 bei Budget 10 = TTS99 pro Instanz (Plot 4) | ok |
| CEGAR log, SA edge: Kontrolle ohne Zyklus-Terme (QUBO = Basis-QUBO, nichts aufgenommen) | ok |
| CEGAR log, alle Farben, SA edge cegar: Erfolgsrate = cycle_instance_arm | ok |
| CEGAR log, alle Farben, SA edge cegar: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| CEGAR log, alle Farben, SA edge cegar: TTS99 = cycle_instance_arm | ok |
| CEGAR log, alle Farben, SA edge control: Erfolgsrate = cycle_instance_arm | ok |
| CEGAR log, alle Farben, SA edge control: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| CEGAR log, alle Farben, SA edge control: TTS99 = cycle_instance_arm | ok |
| CEGAR log, alle Farben, SA edge cegar: Erfolgsrate = Original-Records (2026-11-15_17-46-32_job228942) | ok |
| CEGAR log, alle Farben, SA edge control: Erfolgsrate = Original-Records (2026-11-15_17-46-32_job228942) | ok |
| CEGAR log, alle Farben: beste Reads (402): Basis-Energie aus dem Bitstring neu berechnet | ok |
| CEGAR log, alle Farben: beste Reads (402): echte Zyklen aus dem Bitstring neu berechnet | ok |
| CEGAR log, alle Farben: best_* einer Iteration = Read mit der niedrigsten Energie auf dem gesampelten QUBO (best_energy = energies_min) | ok |
| CEGAR log, alle Farben, SA edge cegar: Iterationskurven bei Iteration 10 = Erfolgsrate, Zyklen und ARPD bester Read (Mittel ueber die Instanzen) | ok |
| CEGAR log, alle Farben, SA edge control: Iterationskurven bei Iteration 10 = Erfolgsrate, Zyklen und ARPD bester Read (Mittel ueber die Instanzen) | ok |
| CEGAR log, alle Farben, SA edge cegar: TTS99 bei Budget 10 = TTS99 pro Instanz (Plot 4) | ok |
| CEGAR log, alle Farben, SA edge control: TTS99 bei Budget 10 = TTS99 pro Instanz (Plot 4) | ok |
| CEGAR log, alle Farben, SA edge: Kontrolle ohne Zyklus-Terme (QUBO = Basis-QUBO, nichts aufgenommen) | ok |
| SA cell: Kontrolle in CEGAR log = Kontrolle in CEGAR (alle Iterationskurven ausser Zeiten) | ok |
| SA edge: Kontrolle in CEGAR log = Kontrolle in CEGAR (alle Iterationskurven ausser Zeiten) | ok |
| SA edge: Kontrolle in CEGAR log, alle Farben = Kontrolle in CEGAR (alle Iterationskurven ausser Zeiten) | ok |
| SA cell: Erfolgsrate, p_gs, TTS99 = bisherige Auswertung (analysis.json) | ok |
| SA cell: geloeste Runs aller Zeiten = Records | ok |
| SA edge: Erfolgsrate, p_gs, TTS99 = bisherige Auswertung (analysis.json) | ok |
| SA edge: geloeste Runs aller Zeiten = Records | ok |
| QA cell: Erfolgsrate, p_gs, TTS99 = bisherige Auswertung (analysis.json) | ok |
| QA cell: geloeste Runs aller Zeiten = Records | ok |
| QA edge: Erfolgsrate, p_gs, TTS99 = bisherige Auswertung (analysis.json) | ok |
| QA edge: geloeste Runs aller Zeiten = Records | ok |
| RQ-Read-Metriken (24 zufaellige Instanz x Arm x Zeit) direkt aus den Rohdateien nachgerechnet | ok |
| RQ1: alle vorab festgelegten Tests (p, Holm, Mittel, Zaehlungen, Fits, Grenzen) = bisherige Auswertung (analysis.json) | ok |
| RQ2: alle vorab festgelegten Tests (p, Holm, Mittel, Zaehlungen, Fits, Grenzen) = bisherige Auswertung (analysis.json) | ok |
| RQ3: alle vorab festgelegten Tests (p, Holm, Mittel, Zaehlungen, Fits, Grenzen) = bisherige Auswertung (analysis.json) | ok |
| Zeit pro Aufruf (aus den Iterationen) = t_read * Reads (aus instance_arm) | ok |
| Preprocessing: Variablen-Reduktion = 1 - nachher/vorher | ok |
| RQ1 ohne die 5 Trainingsinstanzen (98 Instanzen): jede Zeile von Table 3 (cell vs. edge) behaelt Gewinner und Signifikanz (p < 0.05) | ok |
| Annealing cell: TTS99 je Zeit (geom. Mittel, 16 ueberall loesbare) und Erfolgsrate je Zeit = bisherige Auswertung | ok |
| Annealing edge: TTS99 je Zeit (geom. Mittel, 23 ueberall loesbare) und Erfolgsrate je Zeit = bisherige Auswertung | ok |
