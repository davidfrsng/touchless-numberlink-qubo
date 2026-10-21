# Annealing-Zeit, QA edge (97 einbettbare Instanzen)

| Zeit [µs] | Erfolgsrate | TTS99 pro Read (n = 23) [s] | TTS99 pro Run (n = 23) [s] | Coverage | Grad | echte Zyklen | gesamt |
|---|---|---|---|---|---|---|---|
| 20 | 0.185 | 0.034 | 0.420 | 10.83 | 23.52 | 0.12 | 34.46 |
| 50 | 0.203 | 0.023 | 0.386 | 10.33 | 23.16 | 0.12 | 33.61 |
| 100 | 0.216 | 0.017 | 0.374 | 10.08 | 22.77 | 0.13 | 32.98 |
| 200 | 0.226 | 0.018 | 0.470 | 9.73 | 22.42 | 0.12 | 32.27 |
| 400 | 0.233 | 0.022 | 0.670 | 9.57 | 22.37 | 0.12 | 32.06 |
| 400, nach CEGAR | 0.249 | – | 0.670 | 9.36 | 22.04 | 0.11 | 31.51 |
| 400, Kontrolle | 0.239 | – | 0.670 | 9.37 | 22.15 | 0.09 | 31.61 |

Erfolgsrate und Verletzungen: Mittel über die einbettbaren Instanzen bzw. Runs; Verletzungen im besten Read jedes Runs (neue Definition). TTS99 pro Read: vorab festgelegte Definition (t_read = QPU-Zeit/1000), geometrisches Mittel über die bei allen 5 Zeiten gelösten Instanzen. TTS99 pro Run: QPU-Zeit aller Aufrufe eines Runs (mit CEGAR inkl. Zusatziterationen), Erfolg = gelöste Runs, geometrisches Mittel über die überall gelösten Instanzen. CEGAR und Kontrolle nur bei 400 µs (cycle_static_local).
