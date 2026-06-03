# Zusammenfassung der Arbeit mit Claude — Flow Free QUBO

## Kontext / Ziel
Bachelorarbeit: Flow Free als QUBO formulieren und mit Simulated Annealing (SA) lösen — 1:1 übertragbar auf Quantum Annealing (QA). Cell-Color-Encoding `x_{v,c}` (eine Binärvariable pro Zelle × Farbe).

## QUBO-Formulierung
- **H_cover = A · (1 − Σ_c x_{v,c})²** — jede Zelle bekommt genau eine Farbe.
- **H_deg = B · x_v · (Σ_u x_u − d)²** — Grad-Constraint (d=1 für Endpunkte, d=2 für Innenzellen). Kubisch → mit **Rosenberg-Penalty** quadratisiert (Hilfsvariablen y_aux = x_a · x_b).
- **No-Good-Cycle-Penalty M·∏x** — wird per CEGAR nachträglich für entdeckte Zyklen ergänzt (kaskadierte Rosenberg-Reduktion).

## Solver-Skripte (in `experiments/`)

### `sa_solver_easy.py` — Minimal-SA
- Pures SA auf der Cell-Color-QUBO, kein CEGAR, kein Tabu, kein Polish.
- Defaults: `num_reads=5000, num_sweeps=5000, A=50, B=20, M=300`.
- Endpunkte werden im BQM fixiert (`bqm.fix_variable`).
- Verifier prüft Coverage, Endpunkte, Grad, Konnektivität (BFS für Zyklen), **Mehrfach-Farben-Zellen** explizit.
- Grafische Ausgabe via `visualize.draw_instance`.

### `sa_solver.py` — Multi-Seed Best-of-K (CEGAR verworfen)
- K unabhängige Cold-Start-Solves auf identischer QUBO mit unterschiedlichen Seeds.
- Pro Run: SA → Tabu → SteepestDescent-Polish. Gewinnt Lösung mit (a) wenigsten Zyklus-Zellen, (b) bei Gleichstand niedrigster Energie. Früher Abbruch bei 0 Zyklen.
- Defaults: `num_runs=4, sa_reads=600, sa_sweeps=3000, tabu_timeout_ms=1500, A=50, B=20, M=300`.
- Verifier wie oben (mit Multi-Color-Check).

### `visualize.py`
- Zeichnet Instanz (mit/ohne Lösung) als matplotlib-Plot, speichert PNG.
- Liest Instanz dynamisch via `importlib.util.spec_from_file_location` aus Argument-Pfad.

Alle drei Skripte nehmen Instanz-Pfad als CLI-Argument (Default: `5x5/normal/v1` bzw. `4x4/normal/v1`).

## Instanz-Struktur (`experiments/{3x3,4x4,5x5}/`)

Unterordner pro Lösbarkeit:
- `normal/` — eine reguläre Lösung
- `keine_loesung/` — beweisbar unlösbar
- `mehrere_loesungen/` — multiple Lösungen (noch leer)

### Aktuell vorhandene Instanzen
| Pfad | Inhalt | Status |
|------|--------|--------|
| `4x4/normal/v1.py` | `xxx1,x3xx,xx2x,2x31`, 3 Farben | lösbar (SA findet Optimum bei 5000×5000) |
| `4x4/keine_loesung/v2.py` | `xxxx,x2xx,xx1x,1xx2`, 2 Farben | unlösbar (Paritäts-Argument: 8.5 weiße Zellen nötig, nur 8 vorhanden) |
| `4x4/keine_loesung/v3.py` | `2xx1,xxxx,xxxx,1xx2`, 2 Farben | unlösbar (Diagonalen kreuzen) |
| `4x4/keine_loesung/v4.py` | `12xx,xxxx,xxxx,12xx`, 2 Farben | unlösbar (Endpunkt (1,0) bekommt zwangsweise 2 gleichfarbige Nachbarn statt 1) |
| `5x5/normal/v1.py` | Original-Level 3, 5 Farben | lösbar mit CEGAR-Solver |

## Wichtige Erkenntnisse

### Zyklen-Problem in pure-SA
Das Cell-Color-Encoding allein kann **isolierte Zyklen nicht verhindern** (jede Zyklus-Zelle hat 2 gleichfarbige Nachbarn → Grad-Constraint zufrieden). Lösung: **CEGAR-Schleife** mit nachträglichen No-Good-Penalties pro Farbe (gezielter als ein großer Mix-Penalty).

### Verifier-Bug gefixt
Multi-Color-Zellen (`solution[(x,y)] = -1`) wurden durch `if c < 0: continue` im Grad-Check stillschweigend übersprungen. Fix: explizite Verletzungs-Meldung in beiden Solvern.

### v4 ist unlösbar (entgegen ursprünglicher Annahme)
**Beweis-Skizze:** (0,0) zwingt (0,1)=C1, (0,3) zwingt (0,2)=C1. Da (0,1) Innenzelle ist und schon 2 gleichfarbige Nachbarn hat, muss (1,1)=C2. Aber (1,0) ist Endpunkt und hätte mit (2,0)=C2 + (1,1)=C2 zwei gleichfarbige Nachbarn statt 1 → ✗.

**Quelle (online), die v4 als lösbar bezeichnete**, nutzte eine schwächere Regel (nur Konnektivität). Klassisches Flow Free / die akademische QUBO-Formulierung verlangt strikten **einfachen Pfad** ohne Selbstberührung — das ist genau, was `H_deg` mit d=1/d=2 kodiert.

### Lösung = Cell-Coloring (nicht explizite Pfade)
Pfade sind aus dem Cell-Coloring eindeutig per BFS rekonstruierbar. Position-Encoding `x_{v,c,k}` würde auf O(n²·k) Variablen anschwellen — nicht nötig.

## Aktueller Stand / Strategiewechsel (2026-05-01)

### CEGAR auf 5×5 hat versagt
- Penalty-Stacking führte zu Thrashing: Zyklen oszillierten (3→5→4→…), Energie explodierte teilweise von −1090 auf +9230.
- Mehrere Versuche (Warm-Start, größeres Budget, M_cycle hochziehen, max_iter reduzieren) brachten keine Stabilisierung.
- Ursache: Jeder neue No-Good-Penalty verformt die Energielandschaft, alte Minima werden destabilisiert ohne dass ein zyklenfreies Minimum besser greifbar wird.

### Neue Strategie: Multi-Seed Best-of-K (in `sa_solver.py`)
- CEGAR komplett entfernt. Identische QUBO über alle Runs.
- 4 unabhängige Cold-Starts mit unterschiedlichen Seeds (`seed + k*17`).
- Pro Run vollständiger SA + Tabu + SteepestDescent-Polish.
- Diversität durch Seeds, nicht durch Penalty-Verformung.
- Ziel: <60s Gesamtlaufzeit, 1:1 auf QA übertragbar (Sampler tauschen).
- **Status: noch zu evaluieren auf 5×5/normal/v1.**

## Offen / Nächste Schritte (möglich)
- Multi-Seed Best-of-K auf 5×5 testen.
- Falls weiter erfolglos: 5×5×5 Cell-Color-SA strukturell zu schwer → MTZ-Potential-Encoding für Zyklenausschluss in Erwägung ziehen.
- Echte Mehrfach-Lösung-Instanz entwerfen (auf 4×4 schwierig, eher 5×5+).
- 3×3-Instanzen erstellen.
