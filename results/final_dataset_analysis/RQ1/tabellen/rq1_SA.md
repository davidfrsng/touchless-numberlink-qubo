# cell gegen edge unter SA, 103 Instanzen

| Metrik | cell | edge | Test | p | p (Holm) |
|---|---|---|---|---|---|
| # Instanzen gelöst (> 0 %) | 58 | **94** | McNemar | <0.001 *** | <0.001 |
| # Instanzen gelöst (≥ 50 %) | 43 | **81** | McNemar | <0.001 *** | <0.001 |
| # Instanzen gelöst (100 %) | 33 | **70** | McNemar | <0.001 *** | <0.001 |
| mittlere Erfolgsrate [%] (alle 103) | 43.6 | **79.9** | Wilcoxon | <0.001 *** | <0.001 |
| mittleres p_gs (alle 103) | 0.1537 | **0.3866** | Wilcoxon | <0.001 *** | <0.001 |
| Median TTS99 CPU (beide gelöst, n = 58) [s] | 3.493 | **0.220** | Wilcoxon (log) | <0.001 *** | <0.001 |
| mittlere CPU-Zeit pro Aufruf [s] (n = 103) | 28.068 | **19.923** | Wilcoxon | <0.001 *** | <0.001 |
| korrekte Zellen, bester Read [%] (n = 103) | 73.8 | **91.0** | Wilcoxon | <0.001 *** | <0.001 |
| Runs mit echtem Zyklus im besten Read [%] (n = 103) | 48.6 | **8.3** | Wilcoxon | <0.001 *** | <0.001 |
| Runs mit Coverage-Verletzung im besten Read [%] (n = 103) | **1.5** | 18.7 | Wilcoxon | <0.001 *** | <0.001 |
| Runs mit Grad-Verletzung im besten Read [%] (n = 103) | 56.4 | **20.1** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere QUBO-Variablen (n = 103) | 441 | **210** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere Hilfsvariablen (n = 103) | 299 | **0.0** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere quadratische Terme (n = 103) | **1737** | 2829 | Wilcoxon | <0.001 *** | <0.001 |

McNemar für gelöste Instanzen, sonst Wilcoxon gepaart; fett = signifikant besser (p < 0.05). p (Holm): vorab festgelegte Zeilen in der Holm-Familie von RQ1, zusätzliche Metriken (Zeiten, Reads, Embedding-Suche) in einer eigenen Familie. Nicht einbettbar zählt als nicht gelöst. TTS99 = t_read · ln(0.01) / ln(1 − p_gs) mit t_read = Zeit pro Read (QA: QPU-Access-Zeit eines Aufrufs / 1000 Reads, SA: CPU-Zeit / 100 Reads) und p_gs gepoolt über die Runs (vorab festgelegte Definition); TTS99 kann daher kürzer sein als ein einzelner Aufruf. Erfolgsrate edge − cell: +36.3 Punkte, 95-%-Bootstrap-Intervall [29.1, 43.8] (gepaart über die 103 Instanzen, 20000 Resamples, Seed 0).
