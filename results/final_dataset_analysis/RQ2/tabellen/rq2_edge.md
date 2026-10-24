# SA gegen QA (400 µs), edge, 103 Instanzen

| Metrik | SA | QA | Test | p | p (Holm) |
|---|---|---|---|---|---|
| # Instanzen gelöst (> 0 %) | **94** | 26 | McNemar | <0.001 *** | <0.001 |
| # Instanzen gelöst (≥ 50 %) | **81** | 22 | McNemar | <0.001 *** | <0.001 |
| # Instanzen gelöst (100 %) | **70** | 21 | McNemar | <0.001 *** | <0.001 |
| mittlere Erfolgsrate [%] (alle 103) | **79.9** | 21.9 | Wilcoxon | <0.001 *** | <0.001 |
| mittleres p_gs (alle 103) | **0.3866** | 0.0954 | Wilcoxon | <0.001 *** | <0.001 |
| Median TTS99 (SA CPU, QA QPU; beide gelöst, n = 26) [s] | 0.053 | 0.071 | Wilcoxon (log) | 0.582 n.s. | 0.747 |
| Spearman(L, log10 TTS QA − SA) (n = 26) | ρ = 0.75 |  | Spearman | <0.001 *** | <0.001 |
| Spearman(L, p_gs SA − QA) (n = 103) | ρ = -0.65 |  | Spearman | <0.001 *** | <0.001 |
| mittlere ARPD bester Read [%] (n = 97) | **0.2** | 16.2 | Wilcoxon | <0.001 *** | <0.001 |
| korrekte Zellen, bester Read [%] (n = 97) | **92.5** | 46.0 | Wilcoxon | <0.001 *** | <0.001 |
| Runs mit echtem Zyklus im besten Read [%] (n = 97) | **5.9** | 10.8 | Wilcoxon | <0.001 *** | <0.001 |
| Runs mit Coverage-Verletzung im besten Read [%] (n = 97) | **15.3** | 76.0 | Wilcoxon | <0.001 *** | <0.001 |
| Runs mit Grad-Verletzung im besten Read [%] (n = 97) | **16.6** | 76.7 | Wilcoxon | <0.001 *** | <0.001 |
| mittlere ARPD aller Reads [%] (n = 97) | **1.2** | 29.4 | Wilcoxon | <0.001 *** | <0.001 |

McNemar für gelöste Instanzen, sonst Wilcoxon gepaart; fett = signifikant besser (p < 0.05). p (Holm): vorab festgelegte Zeilen in der Holm-Familie von RQ2, zusätzliche Metriken in einer eigenen Familie. Read-Metriken nur auf in QA einbettbaren Instanzen. TTS99 = t_read · ln(0.01) / ln(1 − p_gs) mit t_read = Zeit pro Read (QA: QPU-Access-Zeit eines Aufrufs / 1000 Reads, SA: CPU-Zeit / 100 Reads) und p_gs gepoolt über die Runs (vorab festgelegte Definition); TTS99 kann daher kürzer sein als ein einzelner Aufruf.
