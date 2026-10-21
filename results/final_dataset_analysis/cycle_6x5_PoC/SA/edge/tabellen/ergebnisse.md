# Zyklus-PoC 6x5_v1, SA, edge

## Kontrollmessung: Basis-QUBO gegen QUBO mit Zyklus-Term

| Metrik | ohne Term | mit Term | Test | p |
|---|---|---|---|---|
| M0: Reads mit dem verbotenen Zyklus (beliebige Energie) | 3391 / 10000 (33.9 %) | 51 / 10000 (0.5 %) | Fisher, ohne > mit | < 1e-300 |
| Reads bei E_min, die ein Zyklus sind | 1718 / 4071 (42.2 %) | 0 / 3528 (0.0 %) | Fisher, ohne > mit | < 1e-300 |
| M1: Reads mit gültiger Lösung | 622 / 10000 (6.2 %) | 799 / 10000 (8.0 %) | Fisher, mit > ohne | 6.2e-07 |
| M2: gültig unter den Reads bei E_min | 622 / 4071 (15.3 %) | 799 / 3528 (22.6 %) | Fisher, mit > ohne | 1.4e-16 |
| Reads bei E_min, relaxiert (Selbstberührung) | 1731 / 4071 (42.5 %) | 2729 / 3528 (77.4 %) | – | – |

## CEGAR gegen Kontrolle (100 Runs)

| Metrik | CEGAR | Kontrolle | Test | p |
|---|---|---|---|---|
| Runs: Antwort gültig (Read mit niedrigster Energie) | 100 | 16 | McNemar | 1.0e-25 |
| Runs: gültiger Read gefunden | 100 | 100 | McNemar | 1.000 |

Status der CEGAR-Runs: {'solved': 100}; CEGAR ausgelöst in 0 Runs; in Iteration 1 gelöst: 100.

Fisher einseitig auf Read-Ebene (bei QA sind Reads eines Aufrufs nur näherungsweise unabhängig); McNemar exakt auf Run-Ebene.
