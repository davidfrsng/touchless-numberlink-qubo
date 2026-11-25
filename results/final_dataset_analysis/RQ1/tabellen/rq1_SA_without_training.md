# cell gegen edge unter SA, 98 Instanzen (ohne die 5 Trainingsinstanzen)

| Metrik | cell | edge | Test | p | p (Holm) |
|---|---|---|---|---|---|
| # Instanzen gelöst (> 0 %) | 53 | **89** | McNemar | <0.001 *** | <0.001 |
| # Instanzen gelöst (≥ 50 %) | 39 | **76** | McNemar | <0.001 *** | <0.001 |
| # Instanzen gelöst (100 %) | 29 | **65** | McNemar | <0.001 *** | <0.001 |
| mittlere Erfolgsrate [%] (alle 98) | 41.5 | **78.9** | Wilcoxon | <0.001 *** | <0.001 |
| mittleres p_gs (alle 98) | 0.1315 | **0.3632** | Wilcoxon | <0.001 *** | <0.001 |
| Median TTS99 CPU (beide gelöst, n = 53) [s] | 6.032 | **0.291** | Wilcoxon (log) | <0.001 *** | <0.001 |
| mittlere CPU-Zeit pro Aufruf [s] (n = 98) | 29.081 | **20.664** | Wilcoxon | <0.001 *** | <0.001 |
| korrekte Zellen, bester Read [%] (n = 98) | 72.7 | **90.5** | Wilcoxon | <0.001 *** | <0.001 |
| Runs mit echtem Zyklus im besten Read [%] (n = 98) | 50.5 | **8.8** | Wilcoxon | <0.001 *** | <0.001 |
| Runs mit Coverage-Verletzung im besten Read [%] (n = 98) | **1.5** | 19.7 | Wilcoxon | <0.001 *** | <0.001 |
| Runs mit Grad-Verletzung im besten Read [%] (n = 98) | 58.5 | **21.1** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere QUBO-Variablen (n = 98) | 456 | **217** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere Hilfsvariablen (n = 98) | 310 | **0.0** | Wilcoxon | <0.001 *** | <0.001 |
| mittlere quadratische Terme (n = 98) | **1804** | 2951 | Wilcoxon | <0.001 *** | <0.001 |

McNemar für gelöste Instanzen, sonst Wilcoxon gepaart; fett = signifikant besser (p < 0.05). p (Holm): vorab festgelegte Zeilen in der Holm-Familie von RQ1, zusätzliche Metriken (Zeiten, Reads, Embedding-Suche) in einer eigenen Familie. Nicht einbettbar zählt als nicht gelöst. TTS99 = t_read · ln(0.01) / ln(1 − p_gs) mit t_read = Zeit pro Read (QA: QPU-Access-Zeit eines Aufrufs / 1000 Reads, SA: CPU-Zeit / 100 Reads) und p_gs gepoolt über die Runs (vorab festgelegte Definition); TTS99 kann daher kürzer sein als ein einzelner Aufruf. Ohne die Trainingsinstanzen des Tunings (5x5_normal_v1, 5x5_normal_v3, 5x5_normal_v5, 6x6_normal_v5, 6x6_normal_v6); alle Tests und Holm-Familien neu auf den übrigen Instanzen.
