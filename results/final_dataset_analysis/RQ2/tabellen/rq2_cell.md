# SA gegen QA (400 µs), cell, 103 Instanzen

| Metrik | SA | QA | Test | p | p (Holm) |
|---|---|---|---|---|---|
| # Instanzen gelöst (> 0 %) | **58** | 19 | McNemar | <0.001 *** | <0.001 |
| # Instanzen gelöst (≥ 50 %) | **43** | 15 | McNemar | <0.001 *** | <0.001 |
| # Instanzen gelöst (100 %) | **33** | 12 | McNemar | <0.001 *** | <0.001 |
| mittlere Erfolgsrate [%] (alle 103) | **43.6** | 14.9 | Wilcoxon | <0.001 *** | <0.001 |
| mittleres p_gs (alle 103) | **0.1537** | 0.0302 | Wilcoxon | <0.001 *** | <0.001 |
| Median TTS99 (SA CPU, QA QPU; beide gelöst, n = 19) [s] | 0.191 | 0.136 | Wilcoxon (log) | 0.374 n.s. | 0.747 |
| Spearman(L, log10 TTS QA − SA) (n = 19) | ρ = 0.53 |  | Spearman | 0.019 * | 0.057 |
| Spearman(L, p_gs SA − QA) (n = 103) | ρ = -0.80 |  | Spearman | <0.001 *** | <0.001 |
| mittlere ARPD bester Read [%] (n = 98) | **3.1** | 33.9 | Wilcoxon | <0.001 *** | <0.001 |
| korrekte Zellen, bester Read [%] (n = 98) | **75.5** | 46.2 | Wilcoxon | <0.001 *** | <0.001 |
| Runs mit echtem Zyklus im besten Read [%] (n = 98) | 46.0 | 43.8 | Wilcoxon | 0.343 n.s. | 0.343 |
| Runs mit Coverage-Verletzung im besten Read [%] (n = 98) | **1.1** | 69.7 | Wilcoxon | <0.001 *** | <0.001 |
| Runs mit Grad-Verletzung im besten Read [%] (n = 98) | **54.2** | 82.8 | Wilcoxon | <0.001 *** | <0.001 |
| mittlere ARPD aller Reads [%] (n = 98) | **9.2** | 62.2 | Wilcoxon | <0.001 *** | <0.001 |

McNemar für gelöste Instanzen, sonst Wilcoxon gepaart; fett = signifikant besser (p < 0.05). p (Holm): vorab festgelegte Zeilen in der Holm-Familie von RQ2, zusätzliche Metriken in einer eigenen Familie. Read-Metriken nur auf in QA einbettbaren Instanzen. TTS99 = t_read · ln(0.01) / ln(1 − p_gs) mit t_read = Zeit pro Read (QA: QPU-Access-Zeit eines Aufrufs / 1000 Reads, SA: CPU-Zeit / 100 Reads) und p_gs gepoolt über die Runs (vorab festgelegte Definition); TTS99 kann daher kürzer sein als ein einzelner Aufruf.
