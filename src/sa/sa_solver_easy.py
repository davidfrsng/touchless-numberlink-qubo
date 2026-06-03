"""Minimaler SA-Solver für Flow Free.

Aufruf: python sa_solver_easy.py [instance_modul]
Default-Instanz: 4x4/normal/v1

Ansatz: pures Simulated Annealing auf Cell-Color-QUBO mit
H_cover (Coverage), H_deg (Grad-Constraint) + Rosenberg-Quadratisierung.
Kein CEGAR, kein Tabu, kein Polish — minimal.
1:1 auf QA übertragbar: Sampler tauschen, Rest unverändert.

Importierbar: solve(inst, ...) und verify(inst, solution).
"""
import sys
import time
import importlib.util
from pathlib import Path
from dwave.samplers import SimulatedAnnealingSampler

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # src
from qubo import build_bqm_fixed, reconstruct, DEFAULT_ENCODING  # noqa: E402


def load_instance(arg):
    path = arg if arg.endswith(".py") else arg + ".py"
    spec = importlib.util.spec_from_file_location("inst", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def solve(inst, num_reads=5000, num_sweeps=5000, seed=42,
          A=50.0, B=20.0, M=300.0, allowed=None,
          encoding=DEFAULT_ENCODING):
    bqm = build_bqm_fixed(inst, encoding=encoding,
                          A=A, B=B, M=M, allowed=allowed)

    print(f"BQM ({encoding}): {len(bqm.variables)} Variablen, "
          f"{len(bqm.quadratic)} Terme")
    print(f"SA: {num_reads} Reads × {num_sweeps} Sweeps...")

    start = time.time()
    sampleset = SimulatedAnnealingSampler().sample(
        bqm, num_reads=num_reads, num_sweeps=num_sweeps, seed=seed)
    elapsed = time.time() - start

    best = sampleset.first
    solution = reconstruct(inst, dict(best.sample),
                           encoding=encoding, allowed=allowed)

    return solution, elapsed, best.energy


def verify(inst, solution):
    """Prüft Coverage, Endpunkte, Grad und Konnektivität (Zyklen/Disconnects)."""
    violations = []

    for y in range(inst.HEIGHT):
        for x in range(inst.WIDTH):
            if (x, y) not in solution:
                violations.append(f"  Zelle ({x},{y}) ohne Farbe")
            elif solution[(x, y)] < 0:
                violations.append(f"  Zelle ({x},{y}) MEHRERE Farben gesetzt")

    for c, pts in inst.ENDPOINTS.items():
        for (x, y) in pts:
            if solution.get((x, y)) != c:
                violations.append(
                    f"  Endpunkt ({x},{y}): erwartet {c}, "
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
                f"  {kind} ({x},{y}) Farbe {c}: {same} Nachbarn, "
                f"erwartet {expected}")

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
                violations.append(f"  Zyklus/Disconnect: ({px},{py}) Farbe {c}")

    return violations


if __name__ == "__main__":
    INSTANCE = sys.argv[1] if len(sys.argv) > 1 else "4x4/normal/v1"
    inst = load_instance(INSTANCE)
    print(f"Instanz: {INSTANCE} ({inst.WIDTH}x{inst.HEIGHT}, "
          f"{inst.NUM_COLORS} Farben)\n")
    solution, elapsed, energy = solve(inst)
    print(f"\nEnergie: {energy:.2f}, Zeit: {elapsed:.2f}s\n")

    for y in range(inst.HEIGHT):
        row = ""
        for x in range(inst.WIDTH):
            c = solution.get((x, y), -2)
            if c == -1:
                row += "?  "
            elif c == -2:
                row += ".  "
            else:
                row += f"{c}  "
        print(" ", row)

    print()
    violations = verify(inst, solution)
    if not violations:
        print("✓ Lösung regelkonform.")
    else:
        print(f"✗ {len(violations)} Verletzung(en):")
        for v in violations:
            print(v)

    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from visualize import draw_instance
    status = "✓" if not violations else f"✗ {len(violations)} Verstöße"
    draw_instance(
        inst=inst,
        solution=solution,
        title=f"SA-Easy auf {INSTANCE} — E={energy:.0f}  {status}"
    )
