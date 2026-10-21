# SA gegen QA (20 µs), cell, 103 Instanzen

| Metrik | SA | QA | Test | p | p (Holm) |
|---|---|---|---|---|---|
| # Instanzen gelöst (> 0 %) | **58** | 18 | McNemar | <0.001 *** | <0.001 |
| # Instanzen gelöst (≥ 50 %) | **43** | 12 | McNemar | <0.001 *** | <0.001 |
| # Instanzen gelöst (100 %) | **33** | 10 | McNemar | <0.001 *** | <0.001 |
| mittlere Erfolgsrate [%] (alle 103) | **43.6** | 12.7 | Wilcoxon | <0.001 *** | <0.001 |
| mittleres p_gs (alle 103) | **0.1537** | 0.0176 | Wilcoxon | <0.001 *** | <0.001 |
| Median TTS99 (SA CPU, QA QPU; beide gelöst, n = 18) [s] | 0.180 | 0.054 | Wilcoxon (log) | 0.060 n.s. | 0.120 |
| Spearman(L, log10 TTS QA − SA) (n = 18) | ρ = 0.70 |  | Spearman | 0.001 ** | 0.004 |
| Spearman(L, p_gs SA − QA) (n = 103) | ρ = -0.81 |  | Spearman | <0.001 *** | <0.001 |
| mittlere ARPD bester Read [%] (n = 98) | **3.1** | 39.3 | Wilcoxon | <0.001 *** | <0.001 |
| korrekte Zellen, bester Read [%] (n = 98) | **75.5** | 44.4 | Wilcoxon | <0.001 *** | <0.001 |
| Runs mit echtem Zyklus im besten Read [%] (n = 98) | 46.0 | 44.0 | Wilcoxon | 0.529 n.s. | 0.529 |
| Runs mit Coverage-Verletzung im besten Read [%] (n = 98) | **1.1** | 73.8 | Wilcoxon | <0.001 *** | <0.001 |
| Runs mit Grad-Verletzung im besten Read [%] (n = 98) | **54.2** | 86.0 | Wilcoxon | <0.001 *** | <0.001 |
| mittlere ARPD aller Reads [%] (n = 98) | **9.2** | 69.6 | Wilcoxon | <0.001 *** | <0.001 |

McNemar für gelöste Instanzen, sonst Wilcoxon gepaart; fett = signifikant besser (p < 0.05). p (Holm): vorab festgelegte Zeilen in der Holm-Familie von RQ2, zusätzliche Metriken in einer eigenen Familie. Read-Metriken nur auf in QA einbettbaren Instanzen. TTS99 = t_read · ln(0.01) / ln(1 − p_gs) mit t_read = Zeit pro Read (QA: QPU-Access-Zeit eines Aufrufs / 1000 Reads, SA: CPU-Zeit / 100 Reads) und p_gs gepoolt über die Runs (vorab festgelegte Definition); TTS99 kann daher kürzer sein als ein einzelner Aufruf.
