# RQ3 Grenzen von QA (20 µs), cell

98 einbettbare Instanzen (von 103).

## Vorhersagekraft der Prädiktoren

| Prädiktor | n | Spearman ρ (Erfolg) | p | p (Holm) | logistisch: x bei 50 % | McFadden R² | AUC (je gelöst) | Spearman ρ (TTS, gelöste) | p |
|---|---|---|---|---|---|---|---|---|---|
| max. Chain-Länge | 98 | -0.66 | <0.001 | <0.001 | 3.36 | 0.78 | 0.98 | 0.87 | <0.001 |
| Härte L | 98 | -0.59 | <0.001 | <0.001 | 3.58 | 0.54 | 0.94 | 0.73 | <0.001 |
| Gittergröße N | 98 | -0.50 | <0.001 | <0.001 | 24.06 | 0.27 | 0.86 | 0.18 | 0.464 |
| physikalische Qubits | 98 | -0.66 | <0.001 | <0.001 | 168 | 0.82 | 0.99 | 0.88 | <0.001 |
| QUBO-Variablen | 98 | -0.66 | <0.001 | nicht vorab | 114 | 0.81 | 0.99 | 0.87 | <0.001 |

AUC = Wahrscheinlichkeit, dass eine nie gelöste Instanz einen größeren Wert hat als eine gelöste (1 = trennt perfekt). Spearman der TTS nur auf gelösten Instanzen.

## Erfolgsrate je max. Chain-Länge

| max. Chain | Instanzen | gelöste Runs / Runs | Rate | Wilson-95-%-KI | Instanzen gelöst > 0 |
|---|---|---|---|---|---|
| 2 | 9 | 90 / 90 | 1.000 | [0.959, 1.000] | 9 |
| 3 | 4 | 24 / 40 | 0.600 | [0.446, 0.737] | 4 |
| 4 | 8 | 12 / 80 | 0.150 | [0.088, 0.244] | 3 |
| 5 | 8 | 5 / 80 | 0.062 | [0.027, 0.138] | 2 |
| 6 | 6 | 0 / 60 | 0.000 | [0.000, 0.060] | 0 |
| 7 | 5 | 0 / 50 | 0.000 | [0.000, 0.071] | 0 |
| 8 | 11 | 0 / 110 | 0.000 | [0.000, 0.034] | 0 |
| 9 | 15 | 0 / 150 | 0.000 | [0.000, 0.025] | 0 |
| 10 | 4 | 0 / 40 | 0.000 | [0.000, 0.088] | 0 |
| 11 | 5 | 0 / 50 | 0.000 | [0.000, 0.071] | 0 |
| 12 | 3 | 0 / 30 | 0.000 | [0.000, 0.114] | 0 |
| 13 | 4 | 0 / 40 | 0.000 | [0.000, 0.088] | 0 |
| 14 | 3 | 0 / 30 | 0.000 | [0.000, 0.114] | 0 |
| 15 | 3 | 0 / 30 | 0.000 | [0.000, 0.114] | 0 |
| 16 | 2 | 0 / 20 | 0.000 | [0.000, 0.161] | 0 |
| 18 | 1 | 0 / 10 | 0.000 | [0.000, 0.278] | 0 |
| 19 | 1 | 0 / 10 | 0.000 | [0.000, 0.278] | 0 |
| 21 | 3 | 0 / 30 | 0.000 | [0.000, 0.114] | 0 |
| 22 | 1 | 0 / 10 | 0.000 | [0.000, 0.278] | 0 |
| 23 | 1 | 0 / 10 | 0.000 | [0.000, 0.278] | 0 |
| 25 | 1 | 0 / 10 | 0.000 | [0.000, 0.278] | 0 |

## Grenzen: größte gelöste Instanz und die Wand dahinter

| Achse | größte gelöste (Instanz, Wert) | erste nie gelöste (Instanz, Wert) | größte einbettbare (Instanz, Wert) |
|---|---|---|---|
| Gittergröße N | 6x6_normal_v13 (36) | 5x5_normal_v12 (25) | 9x9_normal_v2 (81) |
| Härte L | 5x5_normal_v11 (4.25) | 6x6_normal_v30 (3.14) | 8x8_normal_v3 (10.80) |
| max. Chain-Länge | 5x5_normal_v15 (5) | 5x5_normal_v12 (4) | 9x9_normal_v2 (25) |
