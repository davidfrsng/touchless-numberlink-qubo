# Solution-Verifier (Regelprüfung)

Prüft eine **konkret gegebene Lösung** gegen die Flow-Free-Regeln.
Beantwortet: *„Ist diese Lösung gültig?"*

## Geprüfte Regeln

1. **Coverage** — jede Zelle hat genau eine Farbe.
2. **Endpunkte** — stimmen mit der Instanz überein.
3. **Grad** — Endpunktzellen haben *genau einen*, Pfadzellen *genau
   zwei* gleichfarbige Nachbarn.
4. **Konnektivität** — pro Farbe ist die gleichfarbige Zellmenge ein
   einfacher Pfad zwischen den Endpunkten (keine Zyklen, keine
   isolierten Komponenten — BFS-Test).

## Aufruf

```bash
python solution_verifier.py <instance_path> <solution_json>
```

Lösungs-JSON-Format (eines davon):

```json
{"solution": {"0,0": 1, "1,0": 1, ...}}
```
oder
```json
{"solution": [[1, 1, 0], [2, 0, 0], ...]}
```
oder direkt ohne `solution`-Wrapper.

Exit-Code: `0` regelkonform · `1` Verletzungen.

## Importierbar

```python
from solution_verifier import verify, load_instance, parse_solution
inst = load_instance("path/to/instance")
violations = verify(inst, solution_dict)
```

Wird intern auch vom **SA-Solver-Experiment** verwendet.

## Abgrenzung zum **Instance-Classifier**

| Aspekt    | **Solution-Verifier**       | **Instance-Classifier**         |
|-----------|-----------------------------|---------------------------------|
| Input     | Instanz + Lösung            | nur Instanz                     |
| Frage     | Ist *diese* Lösung gültig?  | Wie viele Lösungen existieren?  |
| Methode   | Direkte Regelprüfung        | Brute-Force-Suche               |
| Laufzeit  | O(W·H)                      | exponentiell                    |
