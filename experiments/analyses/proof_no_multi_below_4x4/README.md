# Beweis: Keine Mehrfach-Lösungen unter 4×4

## Behauptung

Für alle Gitter `(W, H)` mit `max(W, H) ≤ 4`, **ausgenommen 4×4 selbst**,
und für jede gültige Farbanzahl `1 ≤ C ≤ ⌊W·H/2⌋` gilt:

> Es existiert **keine** Flow-Free-Instanz mit mehr als einer Lösung.

Geprüfte Gitter (per Symmetrie `W ≤ H` ausreichend):
`1×2, 1×3, 1×4, 2×2, 2×3, 2×4, 3×3, 3×4`.

## Methode

Vollständige Enumeration:

1. **Endpunkt-Platzierungen:** Für jedes `(W, H, C)` werden über
   `generate_all` *alle* möglichen Endpunkt-Konfigurationen aufgezählt
   (jeder Farbe genau zwei Endpunkte, paarweise disjunkt).
2. **Brute-Force-Solver:** Pro Instanz liefert `solve_one` *alle*
   gültigen Lösungen via Row-Major-Backtracking mit Grad-Pruning und
   BFS-Konnektivitätsprüfung.
3. **Klassifikation:** Instanzen mit `len(sols) > 1` werden gezählt.
   Ergebnis `0` ⇒ Behauptung bewiesen.

## Ergebnis

`16.339.139` Instanzen geprüft, `0` mit mehr als einer Lösung.
Die Behauptung gilt damit konstruktiv für alle aufgeführten Gitter.

## Aufruf

```bash
python proof_no_multi_below_4x4.py
```

Abhängigkeiten: `src/brute_force/{generate_instances,bruteforce_solve}.py`.

## Bedeutung

4×4 ist also das **kleinste** Gitter, in dem überhaupt
Mehrdeutigkeit möglich ist — relevant für die Wahl der
Benchmark-Instanzen und für Aussagen über
Lösungs-Eindeutigkeits-Abhängigkeit der QUBO-Energielandschaft.
