"""SAT-Solver (Glucose3) + CEGAR-Schleife für Flow Free.

Aufruf: python sat_solver.py [instance_modul]   (default: 5x5/normal/v1)

Importierbar: solve_sat(inst, ...).
"""
import sys
import time
import importlib.util
from pysat.solvers import Glucose3


def load_instance(arg):
    path = arg if arg.endswith(".py") else arg + ".py"
    spec = importlib.util.spec_from_file_location("inst", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def solve_sat(inst, allowed=None, return_stats=False):
    """Loest die Instanz per Glucose3 + CEGAR. Optionales allowed
    ({(x,y): set(erlaubte_farben)}, z.B. aus dem Preprocessing-Filter)
    verbietet (Zelle, Farbe)-Paare als Unit-Klauseln. Der Filter ist sound
    -> aendert die Loesbarkeit nicht, verkleinert nur den Suchraum.

    return_stats=True haengt als 4. Rueckgabewert die akkumulierten,
    DETERMINISTISCHen Glucose3-Zaehler an (accum_stats: conflicts/decisions/
    propagations/restarts ueber alle CEGAR-Iterationen) - ein reproduzierbares
    Aufwandsmass (im Gegensatz zur Wall-Zeit). Default False -> 3-Tupel
    (rueckwaerts-kompatibel)."""
    WIDTH = inst.WIDTH
    HEIGHT = inst.HEIGHT
    NUM_COLORS = inst.NUM_COLORS
    ENDPOINTS = inst.ENDPOINTS
    neighbors = inst.neighbors
    is_endpoint = inst.is_endpoint

    solver = Glucose3()

    def var(x, y, c):
        return (y * WIDTH + x) * NUM_COLORS + c + 1

    # R4: Jede Zelle MINDESTENS eine Farbe
    for y in range(HEIGHT):
        for x in range(WIDTH):
            solver.add_clause([var(x, y, c) for c in range(NUM_COLORS)])

    # R3: Jede Zelle HÖCHSTENS eine Farbe
    for y in range(HEIGHT):
        for x in range(WIDTH):
            for c1 in range(NUM_COLORS):
                for c2 in range(c1 + 1, NUM_COLORS):
                    solver.add_clause([-var(x, y, c1), -var(x, y, c2)])

    # R5: Endpunkte fix
    for c, pts in ENDPOINTS.items():
        for (x, y) in pts:
            solver.add_clause([var(x, y, c)])

    # Preprocessing-Filter (optional): verbotene (Zelle, Farbe)-Paare als
    # Unit-Klauseln. Verkleinert den Suchraum, ohne die Loesbarkeit zu aendern.
    if allowed is not None:
        for y in range(HEIGHT):
            for x in range(WIDTH):
                ok = allowed.get((x, y))
                if ok is None:
                    continue
                for c in range(NUM_COLORS):
                    if c not in ok:
                        solver.add_clause([-var(x, y, c)])

    # Grad-Constraint
    for c in range(NUM_COLORS):
        for y in range(HEIGHT):
            for x in range(WIDTH):
                nvars = [var(nx, ny, c) for (nx, ny) in neighbors(x, y)]

                if is_endpoint(x, y, c):
                    solver.add_clause([-var(x, y, c)] + nvars)
                    for i in range(len(nvars)):
                        for j in range(i + 1, len(nvars)):
                            solver.add_clause(
                                [-var(x, y, c), -nvars[i], -nvars[j]])
                else:
                    for i in range(len(nvars)):
                        remaining = [nvars[j] for j in range(len(nvars))
                                     if j != i]
                        solver.add_clause([-var(x, y, c)] + remaining)
                    for i in range(len(nvars)):
                        for j in range(i + 1, len(nvars)):
                            for k in range(j + 1, len(nvars)):
                                solver.add_clause(
                                    [-var(x, y, c), -nvars[i],
                                     -nvars[j], -nvars[k]])

    print("SAT-Solver läuft...")
    start = time.time()
    iterations = 0

    while True:
        iterations += 1
        if not solver.solve():
            elapsed = time.time() - start
            print(f"Keine Lösung gefunden (nach {iterations} Iterationen).")
            stats = solver.accum_stats() if return_stats else None
            solver.delete()
            if return_stats:
                return None, elapsed, iterations, stats
            return None, elapsed, iterations

        model = solver.get_model()
        solution = {}
        for y in range(HEIGHT):
            for x in range(WIDTH):
                for c in range(NUM_COLORS):
                    if model[var(x, y, c) - 1] > 0:
                        solution[(x, y)] = c

        cycle_cells = []
        for c, pts in ENDPOINTS.items():
            start_pt = pts[0]
            reachable = {start_pt}
            queue = [start_pt]
            while queue:
                cx, cy = queue.pop()
                for nx, ny in neighbors(cx, cy):
                    if ((nx, ny) not in reachable
                            and solution.get((nx, ny)) == c):
                        reachable.add((nx, ny))
                        queue.append((nx, ny))
            for (x, y), col in solution.items():
                if col == c and (x, y) not in reachable:
                    cycle_cells.append((x, y, c))

        if not cycle_cells:
            elapsed = time.time() - start
            print(f"Lösung valide nach {iterations} Iteration(en).")
            stats = solver.accum_stats() if return_stats else None
            solver.delete()
            if return_stats:
                return solution, elapsed, iterations, stats
            return solution, elapsed, iterations

        solver.add_clause([-var(x, y, c) for (x, y, c) in cycle_cells])


if __name__ == "__main__":
    INSTANCE = sys.argv[1] if len(sys.argv) > 1 else "5x5/normal/v1"
    inst = load_instance(INSTANCE)
    print(f"Instanz: {INSTANCE} ({inst.WIDTH}x{inst.HEIGHT}, "
          f"{inst.NUM_COLORS} Farben)\n")
    solution, elapsed, iterations = solve_sat(inst)
    if solution:
        print(f"Zeit: {elapsed:.6f} Sekunden")
        print()
        for y in range(inst.HEIGHT):
            row = ""
            for x in range(inst.WIDTH):
                row += f"{solution[(x, y)]}  "
            print(" ", row)
