# cell gegen edge unter QA (400 µs), 103 Instanzen

| Metrik | cell | edge | Test | p | p (Holm) |
|---|---|---|---|---|---|
| # Instanzen gelöst (> 0 %) | 19 | 26 | McNemar | 0.065 n.s. | 0.131 |
| # Instanzen gelöst (≥ 50 %) | 15 | **22** | McNemar | 0.039 * | 0.117 |
| # Instanzen gelöst (100 %) | 12 | **21** | McNemar | 0.004 ** | 0.020 |
| mittlere Erfolgsrate [%] (alle 103) | 14.9 | **21.9** | Wilcoxon | 0.019 * | 0.075 |
| mittleres p_gs (alle 103) | 0.0302 | **0.0954** | Wilcoxon | <0.001 *** | <0.001 |
| Median TTS99 QPU (beide gelöst, n = 17) [s] | 0.044 | **0.001** | Wilcoxon (log) | 0.003 ** | 0.015 |
| mittlere QPU-Zeit pro Aufruf [s] (n = 97) | 0.575 | **0.572** | Wilcoxon | 0.009 ** | 0.037 |
| korrekte Zellen, bester Read [%] (n = 97) | 46.6 | 46.0 | Wilcoxon | 0.571 n.s. | 0.571 |
| Runs mit echtem Zyklus im besten Read [%] (n = 97) | 43.4 | **10.8** | Wilcoxon | <0.001 *** | <0.001 |
| Runs mit Coverage-Verletzung im besten Read [%] (n = 97) | **69.4** | 76.0 | Wilcoxon | 0.009 ** | 0.037 |
| Runs mit Grad-Verletzung im besten Read [%] (n = 97) | 82.6 | 76.7 | Wilcoxon | 0.067 n.s. | 0.134 |
| mittlerer Chain-Break-Anteil [%] (n = 97) | 0.7 | **0.3** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere Embedding-Suche [s] (n = 97) | 30.617 | **24.956** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere max. Chain-Länge (n = 97) | 8.73 | **5.37** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere Chain-Länge (n = 97) | **2.17** | 3.04 | Wilcoxon | <0.001 *** | <0.001 |
| mittlere physikalische Qubits (n = 97) | 958 | **689** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere QUBO-Variablen (n = 103) | 441 | **210** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere Hilfsvariablen (n = 103) | 299 | **0.0** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere quadratische Terme (n = 103) | **1737** | 2829 | Wilcoxon | <0.001 *** | <0.001 |

McNemar für gelöste Instanzen, sonst Wilcoxon gepaart; fett = signifikant besser (p < 0.05). p (Holm): vorab festgelegte Zeilen in der Holm-Familie von RQ1, zusätzliche Metriken (Zeiten, Reads, Embedding-Suche) in einer eigenen Familie. Nicht einbettbar zählt als nicht gelöst. TTS99 = t_read · ln(0.01) / ln(1 − p_gs) mit t_read = Zeit pro Read (QA: QPU-Access-Zeit eines Aufrufs / 1000 Reads, SA: CPU-Zeit / 100 Reads) und p_gs gepoolt über die Runs (vorab festgelegte Definition); TTS99 kann daher kürzer sein als ein einzelner Aufruf. Erfolgsrate edge − cell: +7.1 Punkte, 95-%-Bootstrap-Intervall [2.3, 12.6] (gepaart über die 103 Instanzen, 20000 Resamples, Seed 0).
