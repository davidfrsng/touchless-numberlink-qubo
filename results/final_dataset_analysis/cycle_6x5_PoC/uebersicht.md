# Zyklus-PoC 6x5_v1: Übersicht

Frage: Gibt es eine Instanz, bei der Reads die minimale QUBO-Energie erreichen, aber wegen eines Zyklus keine gültige Lösung sind? Und beseitigt der Zyklus-Term das?

| Solver | Encoding | Reads bei E_min, davon Zyklus: ohne Term | mit Term | Fisher p | Reads mit verbotenem Zyklus: ohne | mit | Fisher p | Runs Antwort gültig CEGAR / Kontrolle | p |
|---|---|---|---|---|---|---|---|---|---|
| SA | cell | 150 von 178 | 0 von 66 | 1.6e-37 | 2304 / 10000 | 312 / 10000 | < 1e-300 | 55 / 16 | 3.6e-12 |
| SA | edge | 1718 von 4071 | 0 von 3528 | < 1e-300 | 3391 / 10000 | 51 / 10000 | < 1e-300 | 100 / 16 | 1.0e-25 |
| QA | cell | 0 von 0 | 0 von 0 | – | 1490 / 50000 | 1500 / 50000 | 0.581 | 0 / 0 | 1.000 |
| QA | edge | 0 von 0 | 0 von 0 | – | 354 / 50000 | 719 / 50000 | 1.000 | 0 / 0 | 1.000 |

Beweisbild: `beweis/`; Plots, Tabellen und Daten je Solver und Encoding in `SA/` und `QA/`.
