"""Solution-Verifier: prüft eine konkrete Lösung gegen die Flow-Free-
Spielregeln.

Geprüft wird:
  - Coverage: jede Zelle hat genau eine Farbe.
  - Endpunkte: stimmen mit der Instanz überein.
  - Grad: 1 für Endpunkte, 2 für Pfadzellen (gleichfarbige Nachbarn).
  - Konnektivität: keine Zyklen, keine Disconnects (BFS pro Farbe).

Aufruf:
  python solution_verifier.py <instance_path> <solution_json>

  solution_json: Datei mit {"solution": {"x,y": color, ...}} ODER
                 {"solution": [[c, c, ...], ...]} ODER direkt das Format
                 ohne "solution"-Wrapper.

Importierbar:
  from solution_verifier import verify, parse_solution, load_instance
"""
import sys
import json
import importlib.util
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
RESULTS_DIR = ROOT / "results" / "solution_verifier"
RUN_DIR = RESULTS_DIR / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def load_instance(arg):
    path = arg if str(arg).endswith(".py") else str(arg) + ".py"
    spec = importlib.util.spec_from_file_location("inst", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def parse_solution(data, inst):
    """Akzeptiert dict {"x,y": c} oder 2D-Liste."""
    sol = {}
    if isinstance(data, dict):
        for key, c in data.items():
            x, y = map(int, key.split(","))
            sol[(x, y)] = int(c)
    elif isinstance(data, list):
        for y, row in enumerate(data):
            for x, c in enumerate(row):
                sol[(x, y)] = int(c)
    else:
        raise ValueError("solution muss dict oder 2D-Liste sein.")
    return sol


def verify(inst, solution):
    """Prüft alle Spielregeln. Liefert Liste von Verstößen (leer = OK)."""
    violations = []

    for y in range(inst.HEIGHT):
        for x in range(inst.WIDTH):
            if (x, y) not in solution:
                violations.append(f"Zelle ({x},{y}) ohne Farbe")
            elif solution[(x, y)] < 0:
                violations.append(f"Zelle ({x},{y}) MEHRERE Farben gesetzt")

    for c, pts in inst.ENDPOINTS.items():
        for (x, y) in pts:
            if solution.get((x, y)) != c:
                violations.append(
                    f"Endpunkt ({x},{y}): erwartet Farbe {c}, "
                    f"hat {solution.get((x,y))}")

    for (x, y), c in solution.items():
        if c < 0:
            continue
        same = sum(1 for (nx, ny) in inst.neighbors(x, y)
                   if solution.get((nx, ny)) == c)
        expected = 1 if inst.is_endpoint(x, y, c) else 2
        if same != expected:
            kind = "Endpunkt" if inst.is_endpoint(x, y, c) else "Pfad"
            violations.append(
                f"{kind} ({x},{y}) Farbe {c}: {same} gleichfarbige "
                f"Nachbarn, erwartet {expected}")

    for c, pts in inst.ENDPOINTS.items():
        start_pt = pts[0]
        reachable = {start_pt}
        queue = [start_pt]
        while queue:
            cx, cy = queue.pop()
            for nx, ny in inst.neighbors(cx, cy):
                if ((nx, ny) not in reachable
                        and solution.get((nx, ny)) == c):
                    reachable.add((nx, ny))
                    queue.append((nx, ny))
        for (px, py), col in solution.items():
            if col == c and (px, py) not in reachable:
                violations.append(
                    f"Zyklus/Disconnect: ({px},{py}) Farbe {c}")

    return violations


def main():
    if len(sys.argv) < 3:
        print("Aufruf: python solution_verifier.py "
              "<instance_path> <solution_json>")
        sys.exit(1)

    inst = load_instance(sys.argv[1])
    print(f"Instanz: {sys.argv[1]} "
          f"({inst.WIDTH}x{inst.HEIGHT}, {inst.NUM_COLORS} Farben)")

    sol_path = Path(sys.argv[2])
    if not sol_path.exists():
        print(f"[X] Lösungsdatei nicht gefunden: {sol_path}")
        sys.exit(1)

    with open(sol_path) as f:
        payload = json.load(f)
    sol_data = payload.get("solution", payload)
    solution = parse_solution(sol_data, inst)

    violations = verify(inst, solution)
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    summary = {
        "instance": sys.argv[1],
        "solution_file": str(sol_path),
        "ok": not violations,
        "n_violations": len(violations),
        "violations": violations,
    }
    (RUN_DIR / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nGespeichert: {RUN_DIR / 'summary.json'}")

    if not violations:
        print("\n[OK] Loesung regelkonform.")
        sys.exit(0)
    else:
        print(f"\n[X] {len(violations)} Verletzung(en):")
        for v in violations:
            print(f"  - {v}")
        sys.exit(1)


if __name__ == "__main__":
    main()
