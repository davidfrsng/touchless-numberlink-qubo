# Mappe 1 — Durchbruch 7x7: Reverse Annealing (Cell & Edge)

Datum: 2026-05-30 · Solver: Advantage2_system1 (Zephyr) · Instanz: 7x7 normal v1
(7 Farben, 14 Endpunkte). Beide Encodings lösen das Level erstmals **100 %**.

Kontext: Normale (Forward-)QA blieb auf 7x7 bei E=−336 hängen, obwohl die
gültige Lösung der echte QUBO-Grundzustand ist (E=−441 für Cell, nachgerechnet).
Das war also ein **Sampling-/Härteproblem**, kein Penalty-Problem. Lösung:
**Reverse Annealing** mit klassischem SA-Seed (kostet kein Seed-QPU) — die QPU
muss die schon nahe Lösung nur noch verfeinern.

---

## Experiment A — Cell-Encoding

- **Setup:** `--qubo=cell --reverse=true --anneal_s=0.35`, A=9 / B=3 / M=18,
  1000 reads, 10 Runs, anneal 100 µs, CEGAR (penalty, max_iter=5), Filter an.
- **Ergebnis:** **10/10 gültig**, best = mean **E = −441** (exakter Grundzustand).
- **Ressourcen:** 206 log. Variablen / 665 quad. Terme; Embedding 384 phys.
  Qubits, max-Chain 7; ~277 ms QPU/Run, ~1,74 s Wall.

## Experiment B — Edge-Encoding

- **Setup:** `--qubo=edge --reverse=true --anneal_s=0.35`, A=8 / B=8 / M=0
  (nativ quadratisch, keine Rosenberg-Aux), 1000 reads, 10 Runs, anneal 20 µs,
  CEGAR (penalty, max_iter=5), Filter an.
- **Ergebnis:** **10/10 gültig**, best = mean **E = −1232** (Grundzustand;
  andere Energieskala als Cell, NICHT direkt mit −441 vergleichbar).
- **Ressourcen:** 107 log. Variablen / 527 quad. Terme; Embedding 221 phys.
  Qubits, max-Chain 4; ~267 ms QPU/Run, ~1,63 s Wall.

---

## Vergleich

| Metrik | Edge | Cell |
|---|---|---|
| Erfolgsrate | 10/10 | 10/10 |
| Log. Variablen (nach Fixing) | **107** | 206 |
| Phys. Qubits | **221** | 384 |
| max. Chain-Länge | **4** | 7 |
| Embedding-Suche | **0,74 s** | 3,19 s |
| QPU / Run | **~267 ms** | ~277 ms |
| Anneal-Zeit | **20 µs** | 100 µs |

**Gewinner: Edge.** Gleiche 100 %-Lösung, aber ~halb so viele Qubits, kürzere
Chains (4 statt 7 → weniger Chain-Break-Risiko, bessere Skalierung) und
schnelleres Embedding — sogar mit kürzerer Anneal-Zeit. Der Dichte-Nachteil von
Edge (11 % vs ~1 %) schlägt hier nicht durch.

## Kernaussagen für die BA

1. Reverse Annealing (guter klassischer Seed + Verfeinerung) ist der Hebel bei
   großem Energie-Gap — nicht Penalty-Tuning oder mehr reads.
2. Das nativ-quadratische Edge-Encoding ist auf 7x7 hardware-effizienter als das
   Cell-Encoding (Rosenberg/M), bei gleicher Lösungsqualität.

## Quell-Läufe

- Cell: `results/qa_solver/7x7/cell/2026-05-30_14-03-32/`
- Edge: `results/qa_solver/7x7/edge/2026-05-30_14-59-11/`
