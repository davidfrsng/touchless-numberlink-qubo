# Baseline vs. Getunt - QA (cell-Encoding)

Direkter Vergleich des **naiven Baseline-Modells** gegen die **grid/QPU-getunte** Konfiguration auf identischen Instanzen (cell-QUBO, Advantage2_system1 / Zephyr, Preprocessing-Filter aktiv, CEGAR fuer Zyklen).

- Baseline-Lauf: `results/qa_tuning_cell/_generalization/2026-06-15_15-31-28`
- Getunt-Lauf (eingefroren): `results/qa_tuning_cell/_generalization/2026-06-09_18-54-19`
- Vergleich ist **ergebnisbasiert** (success_rate / TTS via verify()), daher trotz unterschiedlicher Penalties zulaessig. Rohe Energien sind NICHT vergleichbar.

## Verwendete Parameter

| Parameter | Baseline | Getunt |
|---|---|---|
| Encoding | cell | cell |
| Penalties A/B/M | 21 / 1 / 5 | 2 / 1 / 4 |
| Penalty-Herkunft | theoret. Schranke (A>20B, M>4B) | penalty_tuning (Grid-Search, SA) |
| Embedding | Seed 42 (single shot) | best-of-5 Seeds [42,0,1,7,13], min emb_score |
| chain_strength | D-Wave-Standard (kein uniform_torque) | uniform_torque(prefactor=1.2) |
| anneal_mode | standard (forward) | pause-and-quench (forward) |
| annealing_time | 20 us | - (Pause-Schedule) |
| anneal_s / pause_us | - / - | 0.3 / 100 us |
| num_reads | 1000 | 285 |
| CEGAR cycle_max_iter | 5 | 5 |
| Runs / Instanz | 5 | 5 |
| Solver / Topologie | Advantage2_system1 / Zephyr | Advantage2_system1 / Zephyr |

## Ergebnis-Metriken pro Instanz

| Instanz | Satz | success_rate B | success_rate T | p_gs B | p_gs T | TTS_99(QPU) B | TTS_99(QPU) T |
|---|---|---|---|---|---|---|---|
| 4x4_v1 | TRAIN | 100% | 100% | 0.010 | 0.416 | 82.8 s | 0.9 s |
| 6x6_v6 | TRAIN | 100% | 100% | 0.011 | 0.152 | 69.8 s | 3.1 s |
| 5x5_v5 | TRAIN | 0% | 100% | 0.000 | 0.001 | - | 1907.3 s |
| 6x6_v5 | TRAIN | 0% | 0% | 0.000 | 0.000 | - | - |
| 5x5_v1 | TEST | 100% | 100% | 0.014 | 0.100 | 55.1 s | 4.7 s |
| 6x6_v4 | TEST | 100% | 100% | 0.000 | 0.091 | - | 5.2 s |
| 5x5_v4 | TEST | 20% | 80% | 0.000 | 0.010 | - | 92.2 s |
| 5x5_v3 | TEST | 0% | 100% | 0.000 | 0.022 | - | 22.2 s |
| 6x6_v13 | TEST | 0% | 40% | 0.000 | 0.000 | - | - |
| 6x6_v3 | TEST | 0% | 0% | 0.000 | 0.000 | - | - |
| **Mittel** | | **42%** | **72%** | | | | |

## Lesehilfe
- **success_rate** = Anteil der Runs mit gueltiger Flow-Free-Loesung (primaere, robuste Metrik; penalty-unabhaengig via verify()).
- **p_gs** = read-level Grundzustands-Trefferrate. Baseline-p_gs ist sehr niedrig (schwache D-Wave-Standard chain_strength -> wenige reads exakt im Grundzustand), obwohl pro Run oft gueltig.
- **TTS_99(QPU)** wird aus p_gs berechnet -> bei p_gs=0 undefiniert ("-"), auch wenn success_rate=100%. Wo TTS definiert ist, zeigt sich der Tuning-Effekt drastisch (z.B. 4x4_v1: 82.8 s -> 0.9 s).
