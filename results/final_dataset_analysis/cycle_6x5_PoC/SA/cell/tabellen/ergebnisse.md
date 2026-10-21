# Zyklus-PoC 6x5_v1, SA, cell

## Kontrollmessung: Basis-QUBO gegen QUBO mit Zyklus-Term

| Metrik | ohne Term | mit Term | Test | p |
|---|---|---|---|---|
| M0: Reads mit dem verbotenen Zyklus (beliebige Energie) | 2304 / 10000 (23.0 %) | 312 / 10000 (3.1 %) | Fisher, ohne > mit | < 1e-300 |
| Reads bei E_min, die ein Zyklus sind | 150 / 178 (84.3 %) | 0 / 66 (0.0 %) | Fisher, ohne > mit | 1.6e-37 |
| M1: Reads mit gültiger Lösung | 28 / 10000 (0.3 %) | 66 / 10000 (0.7 %) | Fisher, mit > ohne | 5.4e-05 |
| M2: gültig unter den Reads bei E_min | 28 / 178 (15.7 %) | 66 / 66 (100.0 %) | Fisher, mit > ohne | 1.6e-37 |
| Reads bei E_min, relaxiert (Selbstberührung) | 0 / 178 (0.0 %) | 0 / 66 (0.0 %) | – | – |

## CEGAR gegen Kontrolle (100 Runs)

| Metrik | CEGAR | Kontrolle | Test | p |
|---|---|---|---|---|
| Runs: Antwort gültig (Read mit niedrigster Energie) | 55 | 16 | McNemar | 3.6e-12 |
| Runs: gültiger Read gefunden | 55 | 51 | McNemar | 0.503 |

Status der CEGAR-Runs: {'solved': 55, 'no_ground_state': 45}; CEGAR ausgelöst in 58 Runs; in Iteration 1 gelöst: 31.

Fisher einseitig auf Read-Ebene (bei QA sind Reads eines Aufrufs nur näherungsweise unabhängig); McNemar exakt auf Run-Ebene.
