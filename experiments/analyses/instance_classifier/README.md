# Instance-Classifier (Lösbarkeit)

Klassifiziert eine Flow-Free-Instanz per **Brute-Force** nach
Lösungsanzahl:

- `0 Lösungen` → **unlösbar**
- `1 Lösung`  → **eindeutig**
- `N > 1`     → **mehrdeutig** (Anzahl wird angegeben)

## Pipeline

1. **Sanity-Check** der Instanz (Endpunktanzahl, -Position, Kollisionen).
2. **Brute-Force** über `bruteforce_solve.solve_one(W, H, C, endpoints)`
   — Row-Major-Backtracking mit Grad-/Cell-Completion-Pruning + BFS-
   Konnektivitätsprüfung. Zählt **alle** gültigen Lösungen.
3. **Visualisierung** der Instanz und der ersten beiden Lösungen
   (falls vorhanden).

## Aufruf

```bash
python instance_classifier.py <instance_path>
```

Exit-Codes: `0` eindeutig · `1` unlösbar · `2` mehrdeutig.

## ⚠️ Laufzeit

Brute-Force skaliert exponentiell. Richtwerte:

| Gitter | Farben | Größenordnung |
|--------|--------|---------------|
| 3×3    | beliebig | < 1s        |
| 4×4    | ≤ 4    | wenige Sek.   |
| 5×5    | 3–4    | Sek. bis Minuten |
| ≥ 6×6  | viele  | unpraktikabel |

## Abgrenzung zum **Solution-Verifier**

| Aspekt    | **Instance-Classifier**         | **Solution-Verifier**        |
|-----------|---------------------------------|------------------------------|
| Input     | nur Instanz                     | Instanz + Lösung             |
| Frage     | Wie viele Lösungen existieren?  | Ist *diese* Lösung gültig?   |
| Methode   | Brute-Force-Suche               | Direkte Regelprüfung         |
| Laufzeit  | exponentiell                    | O(W·H)                       |
