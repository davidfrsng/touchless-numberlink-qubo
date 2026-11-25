# cell gegen edge unter QA (400 µs), 98 Instanzen (ohne die 5 Trainingsinstanzen)

| Metrik | cell | edge | Test | p | p (Holm) |
|---|---|---|---|---|---|
| # Instanzen gelöst (> 0 %) | 15 | 22 | McNemar | 0.065 n.s. | 0.131 |
| # Instanzen gelöst (≥ 50 %) | 12 | **19** | McNemar | 0.016 * | 0.062 |
| # Instanzen gelöst (100 %) | 10 | **18** | McNemar | 0.008 ** | 0.039 |
| mittlere Erfolgsrate [%] (alle 98) | 12.7 | **19.7** | Wilcoxon | 0.017 * | 0.062 |
| mittleres p_gs (alle 98) | 0.0231 | **0.0792** | Wilcoxon | <0.001 *** | 0.002 |
| Median TTS99 QPU (beide gelöst, n = 13) [s] | 0.037 | **0.001** | Wilcoxon (log) | 0.006 ** | 0.037 |
| mittlere QPU-Zeit pro Aufruf [s] (n = 92) | 0.576 | **0.573** | Wilcoxon | 0.010 ** | 0.039 |
| korrekte Zellen, bester Read [%] (n = 92) | 44.6 | 44.3 | Wilcoxon | 0.642 n.s. | 0.642 |
| Runs mit echtem Zyklus im besten Read [%] (n = 92) | 44.9 | **11.2** | Wilcoxon | <0.001 *** | <0.001 |
| Runs mit Coverage-Verletzung im besten Read [%] (n = 92) | **72.2** | 78.4 | Wilcoxon | 0.016 * | 0.049 |
| Runs mit Grad-Verletzung im besten Read [%] (n = 92) | 84.8 | 79.0 | Wilcoxon | 0.069 n.s. | 0.138 |
| mittlerer Chain-Break-Anteil [%] (n = 92) | 0.8 | **0.3** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere Embedding-Suche [s] (n = 92) | 32.075 | **26.210** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere max. Chain-Länge (n = 92) | 9.01 | **5.51** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere Chain-Länge (n = 92) | **2.20** | 3.11 | Wilcoxon | <0.001 *** | <0.001 |
| mittlere physikalische Qubits (n = 92) | 998 | **719** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere QUBO-Variablen (n = 98) | 456 | **217** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere Hilfsvariablen (n = 98) | 310 | **0.0** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere quadratische Terme (n = 98) | **1804** | 2951 | Wilcoxon | <0.001 *** | <0.001 |

McNemar für gelöste Instanzen, sonst Wilcoxon gepaart; fett = signifikant besser (p < 0.05). p (Holm): vorab festgelegte Zeilen in der Holm-Familie von RQ1, zusätzliche Metriken (Zeiten, Reads, Embedding-Suche) in einer eigenen Familie. Nicht einbettbar zählt als nicht gelöst. TTS99 = t_read · ln(0.01) / ln(1 − p_gs) mit t_read = Zeit pro Read (QA: QPU-Access-Zeit eines Aufrufs / 1000 Reads, SA: CPU-Zeit / 100 Reads) und p_gs gepoolt über die Runs (vorab festgelegte Definition); TTS99 kann daher kürzer sein als ein einzelner Aufruf. Ohne die Trainingsinstanzen des Tunings (5x5_normal_v1, 5x5_normal_v3, 5x5_normal_v5, 6x6_normal_v5, 6x6_normal_v6); alle Tests und Holm-Familien neu auf den übrigen Instanzen.
