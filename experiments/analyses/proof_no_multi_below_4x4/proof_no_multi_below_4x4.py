"""Erschöpfender Beweis: Für alle Gitter (W, H) mit max(W, H) ≤ 4,
ausgenommen 4×4 selbst, und alle gültigen Farbanzahlen
1 ≤ C ≤ ⌊W·H/2⌋ gibt es KEINE Flow-Free-Instanz mit mehr als einer
Lösung.

Geprüft: 1×2, 1×3, 1×4, 2×2, 2×3, 2×4, 3×3, 3×4 (und Symmetrie-Duals).

Methode: Vollständige Enumeration aller Endpunkt-Platzierungen pro
(W, H, C) plus Brute-Force aller Lösungen pro Instanz. Wenn die
Gesamtzahl der Mehrfach-Lösungs-Instanzen 0 ist → Behauptung bewiesen.
"""
import sys
import json
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(ROOT / "src" / "brute_force"))

from generate_instances import generate_all
from bruteforce_solve import solve_one

RESULTS_DIR = ROOT / "results" / "proof_no_multi_below_4x4"
RUN_DIR = RESULTS_DIR / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def main():
    # W ≤ H per Symmetrie; beide ≤ 4; (4, 4) ausgeschlossen
    grids = [(W, H) for W in range(1, 5) for H in range(W, 5)
             if (W, H) != (4, 4)]

    print(f"{'Gitter':<8} {'C':>3} {'Instanzen':>10} {'lösbar':>8} "
          f"{'eindeutig':>10} {'>1 Lösung':>10} {'Zeit':>7}")
    print("-" * 64)

    grand_total_instances = 0
    grand_total_multi = 0
    t_start = time.time()
    per_grid = []

    for W, H in grids:
        max_C = (W * H) // 2
        if max_C < 1:
            continue
        for C in range(1, max_C + 1):
            t0 = time.time()
            instances = generate_all(W, H, C)
            multi = 0
            unique = 0
            solvable = 0
            for inst in instances:
                endpoints = [[list(p) for p in pair] for pair in inst]
                sols = solve_one(W, H, C, endpoints)
                n = len(sols)
                if n >= 1:
                    solvable += 1
                if n == 1:
                    unique += 1
                if n > 1:
                    multi += 1
            dt = time.time() - t0
            print(f"{W}x{H:<5} {C:>3} {len(instances):>10} "
                  f"{solvable:>8} {unique:>10} {multi:>10} {dt:>6.2f}s")
            grand_total_instances += len(instances)
            grand_total_multi += multi
            per_grid.append({
                "width": W, "height": H, "colors": C,
                "instances": len(instances),
                "solvable": solvable,
                "unique": unique,
                "multi": multi,
                "seconds": dt,
            })

    t_total = time.time() - t_start
    print("-" * 64)
    print(f"Summe: {grand_total_instances} Instanzen geprüft, "
          f"{grand_total_multi} mit >1 Lösung. Gesamtzeit: {t_total:.2f}s")
    print()
    if grand_total_multi == 0:
        print("[OK] BEWIESEN: Fuer alle Gitter strikt kleiner als 4x4 und")
        print("     alle gueltigen Farbanzahlen besitzt KEINE Flow-Free-")
        print("     Instanz mehr als eine Loesung.")
        proven = True
    else:
        print(f"[X] Gegenbeispiel gefunden: {grand_total_multi} Instanz(en) "
              f"mit >1 Loesung.")
        proven = False

    RUN_DIR.mkdir(parents=True, exist_ok=True)
    summary = {
        "proven": proven,
        "total_instances": grand_total_instances,
        "total_multi_solution": grand_total_multi,
        "total_seconds": t_total,
        "per_grid": per_grid,
    }
    (RUN_DIR / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nGespeichert: {RUN_DIR / 'summary.json'}")


if __name__ == "__main__":
    main()
