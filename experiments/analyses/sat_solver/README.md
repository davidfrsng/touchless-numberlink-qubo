# SAT-Solver-Experiment

Löst eine Flow-Free-Instanz mit dem klassischen SAT-Solver
(Glucose3 + CEGAR-Schleife für Zyklus-Eliminierung).

## Pipeline

1. **Instanz laden.**
2. **CNF-Klauseln erzeugen** für: Zell-Coverage, Höchstens-eine-Farbe,
   Endpunkte, Grad-Constraint (1 für Endpunkte, 2 für Pfadzellen).
3. **Glucose3 lösen.** Ergebnis enthält evtl. noch Zyklen
   (CNF kann Konnektivität nicht direkt ausdrücken).
4. **CEGAR:** Zyklen erkennen (BFS), per No-Good-Klausel verbieten,
   neu lösen — bis zyklenfrei.
5. **Plotten.**

Wrapper auf `src/sat/sat_solver.solve_sat`.

## Aufruf

```bash
python sat_solver_experiment.py <instance_path>
```

Output: Konsolen-Zusammenfassung (Iterationen, Zeit) +
`results/sat_solution_<instance>.png`.

## Vergleich zu SA/QA

Der SAT-Solver ist die **Baseline** für korrekte Lösungen — er findet
garantiert *eine* Lösung wenn sie existiert. SA/QA können dagegen
mit Energie-Quasi-Optima abbrechen. Damit dient SAT als Goldstandard
zur Validierung der QUBO-Formulierung selbst.
