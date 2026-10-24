# RQ3 Grenzen von QA (400 µs), edge

97 einbettbare Instanzen (von 103).

## Vorhersagekraft der Prädiktoren

| Prädiktor | n | Spearman ρ (Erfolg) | p | p (Holm) | logistisch: x bei 50 % | McFadden R² | AUC (je gelöst) | Spearman ρ (TTS, gelöste) | p |
|---|---|---|---|---|---|---|---|---|---|
| max. Chain-Länge | 97 | -0.77 | <0.001 | <0.001 | 3.15 | 0.85 | 0.99 | 0.83 | <0.001 |
| Härte L | 97 | -0.64 | <0.001 | <0.001 | 3.97 | 0.44 | 0.91 | 0.74 | <0.001 |
| Gittergröße N | 97 | -0.60 | <0.001 | <0.001 | 29.22 | 0.34 | 0.89 | 0.08 | 0.711 |
| physikalische Qubits | 97 | -0.77 | <0.001 | <0.001 | 167 | 0.82 | 1.00 | 0.87 | <0.001 |
| QUBO-Variablen | 97 | -0.76 | <0.001 | nicht vorab | 83.47 | 0.76 | 1.00 | 0.84 | <0.001 |

AUC = Wahrscheinlichkeit, dass eine nie gelöste Instanz einen größeren Wert hat als eine gelöste (1 = trennt perfekt). Spearman der TTS nur auf gelösten Instanzen.

## Erfolgsrate je max. Chain-Länge

| max. Chain | Instanzen | gelöste Runs / Runs | Rate | Wilson-95-%-KI | Instanzen gelöst > 0 |
|---|---|---|---|---|---|
| 2 | 14 | 140 / 140 | 1.000 | [0.973, 1.000] | 14 |
| 3 | 12 | 85 / 120 | 0.708 | [0.622, 0.782] | 11 |
| 4 | 13 | 1 / 130 | 0.008 | [0.001, 0.042] | 1 |
| 5 | 22 | 0 / 220 | 0.000 | [0.000, 0.017] | 0 |
| 6 | 11 | 0 / 110 | 0.000 | [0.000, 0.034] | 0 |
| 7 | 9 | 0 / 90 | 0.000 | [0.000, 0.041] | 0 |
| 8 | 5 | 0 / 50 | 0.000 | [0.000, 0.071] | 0 |
| 9 | 3 | 0 / 30 | 0.000 | [0.000, 0.114] | 0 |
| 10 | 2 | 0 / 20 | 0.000 | [0.000, 0.161] | 0 |
| 12 | 2 | 0 / 20 | 0.000 | [0.000, 0.161] | 0 |
| 13 | 2 | 0 / 20 | 0.000 | [0.000, 0.161] | 0 |
| 14 | 1 | 0 / 10 | 0.000 | [0.000, 0.278] | 0 |
| 15 | 1 | 0 / 10 | 0.000 | [0.000, 0.278] | 0 |

## Grenzen: größte gelöste Instanz und die Wand dahinter

| Achse | größte gelöste (Instanz, Wert) | erste nie gelöste (Instanz, Wert) | größte einbettbare (Instanz, Wert) |
|---|---|---|---|
| Gittergröße N | 7x7_normal_v1 (49) | 5x5_normal_v14 (25) | 9x9_normal_v2 (81) |
| Härte L | 7x7_normal_v1 (5.00) | 6x6_normal_v13 (3.14) | 8x8_normal_v3 (10.80) |
| max. Chain-Länge | 5x6_normal_v2 (4) | 5x5_normal_v2 (3) | 9x9_normal_v2 (15) |
