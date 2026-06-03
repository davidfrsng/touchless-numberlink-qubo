"""Instanz-Klassifikator: prüft per Brute-Force, wie viele Lösungen
eine Flow-Free-Instanz besitzt.

Klassifizierung:
  - 0 Lösungen   → unlösbar
  - 1 Lösung     → eindeutig lösbar
  - N > 1        → mehrdeutig

Plus Sanity-Check (Endpunktkollisionen, Anzahl, Bereich) vorab.

Aufruf:
  python instance_classifier.py <instance_path>

WARNUNG: Brute-Force skaliert exponentiell.
"""
import sys
import json
import time
import importlib.util
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC / "brute_force"))
sys.path.insert(0, str(SRC))

from bruteforce_solve import solve_one  # noqa: E402

RESULTS_DIR = ROOT / "results" / "instance_classifier"
RUN_DIR = RESULTS_DIR / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def load_instance(arg):
    path = arg if str(arg).endswith(".py") else str(arg) + ".py"
    spec = importlib.util.spec_from_file_location("inst", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sanity_check_instance(inst):
    issues = []

    if inst.WIDTH < 1 or inst.HEIGHT < 1:
        issues.append(f"Ungültige Dimensionen "
                      f"{inst.WIDTH}x{inst.HEIGHT}")
    if inst.NUM_COLORS < 1:
        issues.append(f"Ungültige Farbanzahl {inst.NUM_COLORS}")

    seen = {}
    for c, pts in inst.ENDPOINTS.items():
        if len(pts) != 2:
            issues.append(f"Farbe {c+1}: {len(pts)} Endpunkte (erwartet 2)")
        for (x, y) in pts:
            if not (0 <= x < inst.WIDTH and 0 <= y < inst.HEIGHT):
                issues.append(f"Farbe {c+1}: Endpunkt ({x},{y}) "
                              f"außerhalb des Gitters")
            if (x, y) in seen:
                issues.append(f"Endpunkt-Kollision ({x},{y}): "
                              f"Farbe {seen[(x,y)]+1} und {c+1}")
            seen[(x, y)] = c

    if len(inst.ENDPOINTS) != inst.NUM_COLORS:
        issues.append(f"NUM_COLORS={inst.NUM_COLORS}, aber "
                      f"{len(inst.ENDPOINTS)} ENDPOINTS-Einträge")

    n_endpoints = sum(len(pts) for pts in inst.ENDPOINTS.values())
    if n_endpoints > inst.WIDTH * inst.HEIGHT:
        issues.append(f"{n_endpoints} Endpunkte passen nicht in "
                      f"{inst.WIDTH*inst.HEIGHT} Zellen")

    return issues


def visualize(inst, inst_label, solution=None, suffix=""):
    try:
        from visualize import draw_instance
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        safe = Path(inst_label).stem
        out = RUN_DIR / f"classifier_{safe}{suffix}.png"
        draw_instance(
            inst=inst,
            solution=solution,
            title=f"Klassifikator: {inst_label}{suffix}",
            out_path=str(out),
            show=False,
        )
        return str(out)
    except Exception as e:
        print(f"  (Visualisierung fehlgeschlagen: {e})")
        return None


def main():
    if len(sys.argv) < 2:
        print("Aufruf: python instance_classifier.py <instance_path>")
        sys.exit(1)

    inst_arg = sys.argv[1]
    inst = load_instance(inst_arg)
    print(f"Instanz: {inst_arg} "
          f"({inst.WIDTH}x{inst.HEIGHT}, {inst.NUM_COLORS} Farben)")
    print()

    print("=== Sanity-Check ===")
    issues = sanity_check_instance(inst)
    if issues:
        print(f"[X] {len(issues)} Issue(s):")
        for i in issues:
            print(f"  - {i}")
        print("\nBrute-Force wird wegen Sanity-Fehlern übersprungen.")
        sys.exit(1)
    print("[OK] Instanz intern konsistent.")
    print()

    print("=== Brute-Force-Lösungssuche ===")
    n_cells = inst.WIDTH * inst.HEIGHT
    if n_cells > 25:
        print(f"  Hinweis: {inst.WIDTH}x{inst.HEIGHT} = {n_cells} Zellen, "
              f"{inst.NUM_COLORS} Farben → kann lange dauern.")

    endpoints = [
        [list(p) for p in inst.ENDPOINTS[c]]
        for c in range(inst.NUM_COLORS)
    ]

    t0 = time.time()
    solutions = solve_one(inst.WIDTH, inst.HEIGHT, inst.NUM_COLORS, endpoints)
    elapsed = time.time() - t0

    n = len(solutions)
    print(f"  {n} Lösung(en) gefunden in {elapsed:.2f}s")
    print()

    print("=== Ergebnis ===")
    if n == 0:
        print("[X] UNLÖSBAR — die Instanz hat keine Lösung.")
    elif n == 1:
        print("[OK] EINDEUTIG — genau eine Lösung.")
    else:
        print(f"[!] MEHRDEUTIG — {n} verschiedene Lösungen.")

    visualize(inst, inst_arg)
    if n >= 1:
        sol_dict = {(x, y): solutions[0][y][x]
                    for y in range(inst.HEIGHT)
                    for x in range(inst.WIDTH)}
        visualize(inst, inst_arg, solution=sol_dict,
                  suffix="_solution1")
    if n >= 2:
        sol_dict = {(x, y): solutions[1][y][x]
                    for y in range(inst.HEIGHT)
                    for x in range(inst.WIDTH)}
        visualize(inst, inst_arg, solution=sol_dict,
                  suffix="_solution2")

    RUN_DIR.mkdir(parents=True, exist_ok=True)
    summary = {
        "instance": inst_arg,
        "num_solutions": n,
        "classification": ("unsolvable" if n == 0
                            else "unique" if n == 1 else "ambiguous"),
        "bruteforce_seconds": elapsed,
        "solutions": solutions,
    }
    (RUN_DIR / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")

    sys.exit(0 if n == 1 else (1 if n == 0 else 2))


if __name__ == "__main__":
    main()
