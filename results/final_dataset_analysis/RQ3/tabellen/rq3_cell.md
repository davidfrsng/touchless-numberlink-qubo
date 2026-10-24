# RQ3 Grenzen von QA (400 µs), cell

98 einbettbare Instanzen (von 103).

## Vorhersagekraft der Prädiktoren

| Prädiktor | n | Spearman ρ (Erfolg) | p | p (Holm) | logistisch: x bei 50 % | McFadden R² | AUC (je gelöst) | Spearman ρ (TTS, gelöste) | p |
|---|---|---|---|---|---|---|---|---|---|
| max. Chain-Länge | 98 | -0.66 | <0.001 | <0.001 | 3.68 | 0.73 | 0.98 | 0.90 | <0.001 |
| Härte L | 98 | -0.61 | <0.001 | <0.001 | 3.69 | 0.53 | 0.95 | 0.59 | 0.008 |
| Gittergröße N | 98 | -0.50 | <0.001 | <0.001 | 25.59 | 0.30 | 0.85 | 0.19 | 0.448 |
| physikalische Qubits | 98 | -0.67 | <0.001 | <0.001 | 191 | 0.79 | 0.99 | 0.86 | <0.001 |
| QUBO-Variablen | 98 | -0.67 | <0.001 | nicht vorab | 125 | 0.79 | 0.98 | 0.85 | <0.001 |

AUC = Wahrscheinlichkeit, dass eine nie gelöste Instanz einen größeren Wert hat als eine gelöste (1 = trennt perfekt). Spearman der TTS nur auf gelösten Instanzen.

## Erfolgsrate je max. Chain-Länge

| max. Chain | Instanzen | gelöste Runs / Runs | Rate | Wilson-95-%-KI | Instanzen gelöst > 0 |
|---|---|---|---|---|---|
| 2 | 9 | 90 / 90 | 1.000 | [0.959, 1.000] | 9 |
| 3 | 4 | 28 / 40 | 0.700 | [0.546, 0.819] | 3 |
| 4 | 8 | 22 / 80 | 0.275 | [0.189, 0.381] | 4 |
| 5 | 8 | 13 / 80 | 0.163 | [0.097, 0.258] | 3 |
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
| Härte L | 5x5_normal_v11 (4.25) | 5x7_normal_v2 (3.83) | 8x8_normal_v3 (10.80) |
| max. Chain-Länge | 5x5_normal_v15 (5) | 5x5_normal_v4 (3) | 9x9_normal_v2 (25) |
