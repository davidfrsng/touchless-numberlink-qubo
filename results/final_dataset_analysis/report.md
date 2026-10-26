# Auswertung auf dem Datensatz

## CEGAR gegen Kontrolle (gueltige Laeufe, Instanzen gepaart)

| Arm | Instanzen | Runs | Zyklen bester Read C / K | p | Erfolgsrate C / K | p | ARPD C / K [%] | p | TTS beide endlich: C schneller / langsamer, p | nur C / nur K endlich, p |
|---|---|---|---|---|---|---|---|---|---|---|
| SA cell | 69 | 555 | 1.50 / 1.80 | 1.5e-06 | 0.428 / 0.249 | 1.2e-06 | 2.86 / 3.65 | 1.3e-04 | 24 / 10 (n=34), 4.0e-04 | 11 / 0, 9.8e-04 |
| SA edge | 33 | 201 | 0.25 / 0.27 | 0.245 | 0.684 / 0.560 | 0.018 | 0.33 / 0.49 | 0.023 | 11 / 15 (n=26), 0.247 | 1 / 1, 1.000 |
| QA cell | 56 | 180 | 0.98 / 1.28 | 0.038 | 0.008 / 0.000 | 0.500 | 33.77 / 34.86 | 0.087 | 0 / 0 (n=0), – | 2 / 0, 0.500 |
| QA edge | 53 | 176 | 0.15 / 0.10 | 0.145 | 0.055 / 0.030 | 0.625 | 14.73 / 15.29 | 0.066 | 1 / 1 (n=2), 1.000 | 2 / 0, 0.500 |

Plots (24): `cegar_vs_control/<arm>/1_zyklen.png`, `2_erfolgsrate.png`, `3_arpd.png`, `4_tts99.png`, `5_erfolgsrate_vs_iteration.png`, `6_zyklen_vs_iteration.png`

## RQ1-RQ3 und Preprocessing

Plots und Tabellen (Markdown, CSV, LaTeX) in `RQ1/`, `RQ2/`, `limitations/` und `preprocessing/`; die vorab festgelegten Tests sind dort identisch zu src/final_experiment/analyze.py (siehe Pruefungen).

## Pruefungen

| Pruefung | Ergebnis |
|---|---|
| SA cell cegar: Erfolgsrate = cycle_instance_arm | ok |
| SA cell cegar: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| SA cell cegar: TTS99 = cycle_instance_arm | ok |
| SA cell control: Erfolgsrate = cycle_instance_arm | ok |
| SA cell control: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| SA cell control: TTS99 = cycle_instance_arm | ok |
| SA edge cegar: Erfolgsrate = cycle_instance_arm | ok |
| SA edge cegar: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| SA edge cegar: TTS99 = cycle_instance_arm | ok |
| SA edge control: Erfolgsrate = cycle_instance_arm | ok |
| SA edge control: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| SA edge control: TTS99 = cycle_instance_arm | ok |
| QA cell cegar: Erfolgsrate = cycle_instance_arm | ok |
| QA cell cegar: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| QA cell cegar: TTS99 = cycle_instance_arm | ok |
| QA cell control: Erfolgsrate = cycle_instance_arm | ok |
| QA cell control: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| QA cell control: TTS99 = cycle_instance_arm | ok |
| QA edge cegar: Erfolgsrate = cycle_instance_arm | ok |
| QA edge cegar: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| QA edge cegar: TTS99 = cycle_instance_arm | ok |
| QA edge control: Erfolgsrate = cycle_instance_arm | ok |
| QA edge control: ARPD = cycle_instance_arm (andere Herleitung: beste Basis-Energie der Zyklus-Runs) | ok |
| QA edge control: TTS99 = cycle_instance_arm | ok |
| QA cell cegar: Erfolgsrate = Original-Records (2026-10-19_15-19-14) | ok |
| QA cell control: Erfolgsrate = Original-Records (2026-10-19_15-19-14) | ok |
| QA edge cegar: Erfolgsrate = Original-Records (2026-10-19_15-19-14) | ok |
| QA edge control: Erfolgsrate = Original-Records (2026-10-19_15-19-14) | ok |
| SA cell cegar: Erfolgsrate = Original-Records (2026-10-20_13-38-17_job224682) | ok |
| SA cell control: Erfolgsrate = Original-Records (2026-10-20_13-38-17_job224682) | ok |
| SA edge cegar: Erfolgsrate = Original-Records (2026-10-20_13-38-17_job224683) | ok |
| SA edge control: Erfolgsrate = Original-Records (2026-10-20_13-38-17_job224683) | ok |
| beste Reads (2224): Basis-Energie aus dem Bitstring neu berechnet | ok |
| beste Reads (2224): echte Zyklen aus dem Bitstring neu berechnet | ok |
| SA cell cegar: Iterationskurven bei Iteration 10 = Erfolgsrate und Zyklen bester Read (Mittel ueber die Instanzen) | ok |
| SA cell control: Iterationskurven bei Iteration 10 = Erfolgsrate und Zyklen bester Read (Mittel ueber die Instanzen) | ok |
| SA edge cegar: Iterationskurven bei Iteration 10 = Erfolgsrate und Zyklen bester Read (Mittel ueber die Instanzen) | ok |
| SA edge control: Iterationskurven bei Iteration 10 = Erfolgsrate und Zyklen bester Read (Mittel ueber die Instanzen) | ok |
| QA cell cegar: Iterationskurven bei Iteration 10 = Erfolgsrate und Zyklen bester Read (Mittel ueber die Instanzen) | ok |
| QA cell control: Iterationskurven bei Iteration 10 = Erfolgsrate und Zyklen bester Read (Mittel ueber die Instanzen) | ok |
| QA edge cegar: Iterationskurven bei Iteration 10 = Erfolgsrate und Zyklen bester Read (Mittel ueber die Instanzen) | ok |
| QA edge control: Iterationskurven bei Iteration 10 = Erfolgsrate und Zyklen bester Read (Mittel ueber die Instanzen) | ok |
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
| Annealing cell cegar: zusaetzlich geloeste Runs bei 400 µs = cycle_runs (3) | ok |
| Annealing cell control: zusaetzlich geloeste Runs bei 400 µs = cycle_runs (0) | ok |
| Annealing edge cegar: zusaetzlich geloeste Runs bei 400 µs = cycle_runs (16) | ok |
| Annealing edge control: zusaetzlich geloeste Runs bei 400 µs = cycle_runs (6) | ok |
| Annealing cell: TTS99 je Zeit (geom. Mittel, 16 ueberall loesbare) und Erfolgsrate je Zeit = bisherige Auswertung | ok |
| Annealing edge: TTS99 je Zeit (geom. Mittel, 23 ueberall loesbare) und Erfolgsrate je Zeit = bisherige Auswertung | ok |
