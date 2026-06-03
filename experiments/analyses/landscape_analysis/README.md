# Energielandschafts-Analyse: schmal-hoch vs. breit-flach

## Frage

Welcher Sampler hat *strukturellen* Vorteil auf dieser QUBO-Landschaft?

- **QA (Quantum Annealing):** Tunnelt durch Barrieren. Rate ≈ `exp(-d·√h)`
  ⇒ profitiert von **schmalen, hohen** Barrieren (kleines `d`,
  großes `h`).
- **SA (Simulated Annealing):** Klettert thermisch über Barrieren.
  Rate pro Schritt ≈ `exp(-h/T)`, aber jeder Bit-Flip einzeln
  ⇒ kommt mit **breiten, flachen** Barrieren besser klar.

## Methode

1. **Minima-Population:** SA mit `num_reads = 2·NUM_MINIMA` über die
   QUBO-BQM (Endpunkte fixiert) sammeln, niedrigenergetische
   Konfigurationen deduplizieren, Top-`NUM_MINIMA` behalten.
2. **Paar-Barrieren:** Für jedes Paar `(s₁, s₂)`:
   - Differenz-Bits `diff = {v : s₁[v] ≠ s₂[v]}`, Distanz `d = |diff|`.
   - Aus `NUM_ORDERINGS` zufällig geordneten Bit-Flip-Pfaden
     `s₁ → … → s₂` das Maximum-Energy-Profil je Pfad und über alle
     Pfade das Minimum als Barriere `bmax` nehmen.
   - Barrierenhöhe `h = bmax − min(E(s₁), E(s₂))`.
3. **Plot & Heuristik:** Scatter `(d, h)` und Vergleich
   `⟨h⟩` (SA-Cost-Proxy) gegen `⟨d·√h⟩` (QA-Cost-Proxy).

## Aufruf

```bash
python landscape_analysis.py [instance_path] [num_minima] [num_orderings]
# Default: data/4x4/normal/v1, 25, 15
```

Output: `results/landscape_<instance>.png` plus
Konsolen-Zusammenfassung (Median `d`, Median `h`, Quadranten-Verteilung
narrow-tall vs. wide-flat).

## Caveats

- **Pfad-Sampling liefert OBERE Schranke** der minimalen Barriere.
  Echte min-Barriere wäre Dijkstra über den Hamming-Graphen
  (exponentiell viele Knoten ⇒ in der Regel unmöglich).
- **`d·√h` ist phänomenologisch.** Korrektes QA-Scaling braucht das
  *instantane Spektralgap* entlang der Annealing-Trajektorie.
- **Korrelationsartefakt:** Auf rugged-correlated Landscapes wächst
  `h` häufig linear mit `d`, dann ist `d·√h ∝ d^{1.5}` und der
  Heuristik-Vergleich zugunsten QA ist mathematisch (nicht physikalisch)
  getrieben.

## Interpretation

- `⟨d·√h⟩ < ⟨h⟩` ⇒ **Tendenz** zu schmal-hohen Barrieren ⇒ QA *könnte*
  profitieren — aber siehe Caveats, das ist kein Beweis.
- Quadranten am Median-Split (`d_med`, `h_med`) machen die
  Verteilungsstruktur sichtbar: hoher Anteil narrow-tall ist ein
  Tunneling-Hinweis, hoher Anteil wide-flat spricht für reine
  SA-Eignung.

## Bedeutung für die Bachelorarbeit

Diese Analyse ist eine **Vorabschätzung**, ob ein QA-Lauf überhaupt
strukturell motiviert ist, *bevor* QPU-Zeit ausgegeben wird. Sie
ersetzt keine echten Sampler-Vergleichsbenchmarks, hilft aber bei der
Argumentation in der Schreibphase.
