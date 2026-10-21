# Annealing-Zeit, QA cell (98 einbettbare Instanzen)

| Zeit [µs] | Erfolgsrate | TTS99 pro Read (n = 16) [s] | TTS99 pro Run (n = 16) [s] | Coverage | Grad | echte Zyklen | gesamt |
|---|---|---|---|---|---|---|---|
| 20 | 0.134 | 0.050 | 0.373 | 9.10 | 15.55 | 0.68 | 25.33 |
| 50 | 0.137 | 0.047 | 0.409 | 8.69 | 15.07 | 0.72 | 24.48 |
| 100 | 0.152 | 0.045 | 0.410 | 8.36 | 14.55 | 0.68 | 23.59 |
| 200 | 0.154 | 0.052 | 0.543 | 8.15 | 14.30 | 0.72 | 23.17 |
| 400 | 0.156 | 0.063 | 0.791 | 7.89 | 14.03 | 0.69 | 22.62 |
| 400, nach CEGAR | 0.159 | – | 0.791 | 7.75 | 13.85 | 0.69 | 22.28 |
| 400, Kontrolle | 0.156 | – | 0.791 | 7.77 | 13.82 | 0.71 | 22.30 |

Erfolgsrate und Verletzungen: Mittel über die einbettbaren Instanzen bzw. Runs; Verletzungen im besten Read jedes Runs (neue Definition). TTS99 pro Read: vorab festgelegte Definition (t_read = QPU-Zeit/1000), geometrisches Mittel über die bei allen 5 Zeiten gelösten Instanzen. TTS99 pro Run: QPU-Zeit aller Aufrufe eines Runs (mit CEGAR inkl. Zusatziterationen), Erfolg = gelöste Runs, geometrisches Mittel über die überall gelösten Instanzen. CEGAR und Kontrolle nur bei 400 µs (cycle_static_local).
