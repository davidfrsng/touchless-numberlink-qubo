# cell gegen edge unter QA (20 µs), 103 Instanzen

| Metrik | cell | edge | Test | p | p (Holm) |
|---|---|---|---|---|---|
| # Instanzen gelöst (> 0 %) | 18 | 24 | McNemar | 0.109 n.s. | 0.328 |
| # Instanzen gelöst (≥ 50 %) | 12 | 18 | McNemar | 0.070 n.s. | 0.281 |
| # Instanzen gelöst (100 %) | 10 | 15 | McNemar | 0.125 n.s. | 0.328 |
| mittlere Erfolgsrate [%] (alle 103) | 12.7 | **17.4** | Wilcoxon | 0.046 * | 0.231 |
| mittleres p_gs (alle 103) | 0.0176 | **0.0582** | Wilcoxon | <0.001 *** | 0.002 |
| Median TTS99 QPU (beide gelöst, n = 16) [s] | 0.023 | **0.002** | Wilcoxon (log) | 0.016 * | 0.093 |
| mittlere QPU-Zeit pro Aufruf [s] (n = 97) | 0.195 | **0.192** | Wilcoxon | 0.009 ** | 0.036 |
| korrekte Zellen, bester Read [%] (n = 97) | 44.7 | 42.9 | Wilcoxon | 0.171 n.s. | 0.171 |
| Runs mit echtem Zyklus im besten Read [%] (n = 97) | 43.6 | **10.8** | Wilcoxon | <0.001 *** | <0.001 |
| Runs mit Coverage-Verletzung im besten Read [%] (n = 97) | **73.5** | 80.8 | Wilcoxon | 0.009 ** | 0.036 |
| Runs mit Grad-Verletzung im besten Read [%] (n = 97) | 85.9 | 81.4 | Wilcoxon | 0.078 n.s. | 0.156 |
| mittlerer Chain-Break-Anteil [%] (n = 97) | 0.7 | **0.3** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere Embedding-Suche [s] (n = 97) | 30.617 | **24.956** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere max. Chain-Länge (n = 97) | 8.73 | **5.37** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere Chain-Länge (n = 97) | **2.17** | 3.04 | Wilcoxon | <0.001 *** | <0.001 |
| mittlere physikalische Qubits (n = 97) | 958 | **689** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere QUBO-Variablen (n = 103) | 441 | **210** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere Hilfsvariablen (n = 103) | 299 | **0.0** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere quadratische Terme (n = 103) | **1737** | 2829 | Wilcoxon | <0.001 *** | <0.001 |

McNemar für gelöste Instanzen, sonst Wilcoxon gepaart; fett = signifikant besser (p < 0.05). p (Holm): vorab festgelegte Zeilen in der Holm-Familie von RQ1, zusätzliche Metriken (Zeiten, Reads, Embedding-Suche) in einer eigenen Familie. Nicht einbettbar zählt als nicht gelöst. TTS99 = t_read · ln(0.01) / ln(1 − p_gs) mit t_read = Zeit pro Read (QA: QPU-Access-Zeit eines Aufrufs / 1000 Reads, SA: CPU-Zeit / 100 Reads) und p_gs gepoolt über die Runs (vorab festgelegte Definition); TTS99 kann daher kürzer sein als ein einzelner Aufruf.
