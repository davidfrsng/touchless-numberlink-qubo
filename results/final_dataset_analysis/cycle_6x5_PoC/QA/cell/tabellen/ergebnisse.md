# Zyklus-PoC 6x5_v1, QA (400 µs), cell

## Kontrollmessung: Basis-QUBO gegen QUBO mit Zyklus-Term

| Metrik | ohne Term | mit Term | Test | p |
|---|---|---|---|---|
| M0: Reads mit dem verbotenen Zyklus (beliebige Energie) | 1490 / 50000 (3.0 %) | 1500 / 50000 (3.0 %) | Fisher, ohne > mit | 0.581 |
| Reads bei E_min, die ein Zyklus sind | 0 / 0 | 0 / 0 | Fisher, ohne > mit | – |
| M1: Reads mit gültiger Lösung | 0 / 50000 (0.0 %) | 0 / 50000 (0.0 %) | Fisher, mit > ohne | 1.000 |
| M2: gültig unter den Reads bei E_min | 0 / 0 | 0 / 0 | Fisher, mit > ohne | – |
| Reads bei E_min, relaxiert (Selbstberührung) | 0 / 0 | 0 / 0 | – | – |

## CEGAR gegen Kontrolle (100 Runs)

| Metrik | CEGAR | Kontrolle | Test | p |
|---|---|---|---|---|
| Runs: Antwort gültig (Read mit niedrigster Energie) | 0 | 0 | McNemar | 1.000 |
| Runs: gültiger Read gefunden | 0 | 0 | McNemar | 1.000 |

Status der CEGAR-Runs: {'no_ground_state': 100}; CEGAR ausgelöst in 0 Runs; in Iteration 1 gelöst: 0.

Fisher einseitig auf Read-Ebene (bei QA sind Reads eines Aufrufs nur näherungsweise unabhängig); McNemar exakt auf Run-Ebene.
