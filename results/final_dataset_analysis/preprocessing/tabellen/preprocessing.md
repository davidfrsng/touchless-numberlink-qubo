# Effekt des Preprocessings auf die QUBO-Größe, 103 Instanzen

| Metrik | ohne | mit | Test | p | p (Holm) |
|---|---|---|---|---|---|
| cell: QUBO-Variablen | 916 | **441** | Wilcoxon | <0.001 *** | – |
| cell: logische Variablen | 185 | **141** | Wilcoxon | <0.001 *** | – |
| cell: Hilfsvariablen | 731 | **299** | Wilcoxon | <0.001 *** | – |
| cell: quadratische Terme | 3007 | **1737** | Wilcoxon | <0.001 *** | – |
| cell: Variablen-Reduktion [%] | – | 52.8 | – | –  | – |
| edge: QUBO-Variablen | 262 | **210** | Wilcoxon | <0.001 *** | – |
| edge: logische Variablen | 262 | **210** | Wilcoxon | <0.001 *** | – |
| edge: Hilfsvariablen | 0.0 | 0.0 | Wilcoxon | 1.000 n.s. | – |
| edge: quadratische Terme | 3922 | **2829** | Wilcoxon | <0.001 *** | – |
| edge: Variablen-Reduktion [%] | – | 22.9 | – | –  | – |
| (Zelle, Farbe)-Paare vorher | – | 255 | – | –  | – |
| nach Endpunkt-Filter | – | 196 | – | –  | – |
| nach Manhattan-Filter | – | 171 | – | –  | – |
| nach Grad-Filter | – | 153 | – | –  | – |

Mittelwerte über alle Instanzen; Wilcoxon gepaart ohne gegen mit. Nur der Effekt auf die Größe ist messbar: alle Runs liefen mit Preprocessing, der Effekt auf Erfolg und TTS lässt sich mit diesen Daten nicht zeigen.
