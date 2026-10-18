# Statisches Verbot lokaler Zyklen (Idee, noch nicht implementiert)

**Status:** Idee vom 2026-10-18. Wird nur umgesetzt, **wenn nach dem Hauptlauf
(`final_experiment`) und dem Zyklus-PoC (`cycle_PoC`) genug QPU-Zeit übrig ist**
(Budget: 50 h, nur gültig bis 31.10.2026). Sonst Future Work im Paper.

## Idee

Zyklen werden bisher nur **lazy** per CEGAR verboten, also erst dann, wenn ein
Read bei E_min einen Zyklus enthält. Alle Zyklen von vornherein zu verbieten,
geht nicht: Es gibt exponentiell viele, und eine globale Zusammenhangs-Bedingung
(Subtour-Eliminierung oder Ordnungsvariablen wie beim TSP) bläht das QUBO so auf,
dass es nicht mehr einbettbar ist.

**Billige lokale Teillösung:** kleine, **lokale Zyklen statisch** verbieten, zuerst
alle **2×2-Blöcke einer Farbe**. Das sind die kleinsten möglichen Zyklen
(r = 4). Erweiterbar auf weitere lokale Muster wie 2×3-Ringe (r = 6) oder
3×3-Ringe um eine Zelle (r = 8); jedes größere Muster kostet mehr Hilfsvariablen
und verbietet seltener auftretende Zyklen. In gescheiterten Reads tauchen
Zyklen sehr häufig auf, weil ein Zyklus lokal alle Grad-Bedingungen erfüllt und
damit ein billiges lokales Minimum ist.

- **Cell:** für jedes 2×2-Quadrat {a, b, c, d} und jede Farbe k
  `H_2x2 = P · x_{a,k} x_{b,k} x_{c,k} x_{d,k}`
- **Edge:** für jedes 2×2-Quadrat und jede Farbe k das Produkt der 4 Kanten
  `e_{ab,k} e_{bd,k} e_{dc,k} e_{ca,k}` (die 4-Kanten-Schleife um das Quadrat)

## Warum das korrekt ist

Eine gültige Lösung enthält nie einen 2×2-Block einer Farbe. Im strengen Modell
(jede Pfadzelle hat genau 2 gleichfarbige Nachbarn, jedes Terminal genau 1) ist
jede Farbe ein induzierter Pfad, und ein induzierter Pfad enthält keinen 4-Kreis.
Ein Block mit Terminal ist ebenfalls unmöglich, weil das Terminal sonst 2
gleichfarbige Nachbarn hätte. Für Edge gilt: Eine gültige Lösung hat keine
geschlossene Kantenschleife. Jede gültige Lösung behält also E_min; die Terme
verbieten nur ungültige Konfigurationen.

## Kosten (vor Implementierung prüfen)

- Anzahl Terme ≤ (W−1)(H−1)·k, nach dem Preprocessing weniger: nur Quadrate, in
  denen Farbe k in allen 4 Zellen erlaubt ist.
- Mit der bisherigen Rosenberg-Kaskade (`add_cycle_penalty`) kostet jeder
  4-Produkt-Term **3 Hilfsvariablen**. Bei 6x6 wird das QUBO dadurch grob doppelt
  so groß; schlecht für das Embedding.
- **Zu prüfen:** Die Reduktion positiver Monome nach Ishikawa (2011) braucht für
  Grad 4 nur ⌊(4−1)/2⌋ = **1 Hilfsvariable** pro Term. Das würde die Kosten stark
  senken. Exaktheit und Gewichte vor dem Einsatz numerisch verifizieren, wie bei
  M = 4B.

## Mögliches Experiment

- **Vergleich:** Basis-QUBO gegen Basis-QUBO + statische 2×2-Terme, sonst alles
  identisch zum Hauptlauf (Parameter, Seeds, beste Annealing-Zeit pro Encoding
  aus dem Hauptlauf).
- **Instanzen:** der informative QA-Bereich (5x5–7x7 aus dem Benchmark) plus die
  Zyklus-Instanzen `6x5/normal/v1` und `5x5/normal/v20`.
- **Arme:** {cell, edge} × {SA, QA}, gepaart, 10 Runs.
- **Metriken:**
  - p_gs pro Read und TTS99
  - Erfolgsrate
  - Anteil der Reads mit (2×2-)Zyklus über alle Reads
  - QUBO-Größe, maximale Chain-Länge, physische Qubits
  - CEGAR-Auslöser
- **Hypothese:** Wenn Zyklen als lokale Minima den Solver ablenken, steigt p_gs
  mit den statischen Termen. Dagegen wirken das größere QUBO und längere Chains.
  Das Experiment misst, welcher Effekt überwiegt.
- **Bezug zum Zyklus-PoC:** Dort hob der *eine* CEGAR-Term die Trefferquote bei SA
  nicht. Statische Terme wirken aber auf *alle* 2×2-Zyklen überall, nicht nur auf
  den einen gefundenen.

## Voraussetzungen, bevor es losgeht

1. Hauptlauf fertig und ausgewertet (beste Annealing-Zeit pro Encoding bekannt).
2. Zyklus-PoC gelaufen.
3. Verbleibendes Budget mit `estimate` prüfen (Paper-Budget bis 31.10.).
4. Wiederverwenden: `src/final_experiment` (Runner, Preflight, Audit), dazu als
   Zusatzschritt im Modellbau die statischen Terme. Preflight erweitern um:
   gültige Lösung behält E_min, jeder 2×2-Block wird angehoben.
