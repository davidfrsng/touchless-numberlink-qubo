"""SA + Tabu + Multi-Seed Best-of-K für Flow Free.
Aufruf: python sa_solver.py [instance_modul]   (default: 5x5/normal/v1)

Importierbar: solve_sa(inst, ...), find_cycles(inst, sol), verify_solution(inst, sol).
"""
import sys
import time
import importlib.util
from pathlib import Path
import dimod
from dwave.samplers import (SimulatedAnnealingSampler,
                            TabuSampler,
                            SteepestDescentSolver)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # src
from qubo import build_qubo  # noqa: E402


def load_instance(arg):
    path = arg if arg.endswith(".py") else arg + ".py"
    spec = importlib.util.spec_from_file_location("inst", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def find_cycles(inst, solution):
    """BFS pro Farbe vom 1. Endpunkt. Gleichfarbige Zellen, die nicht
    erreichbar sind, gehören zu einem Zyklus."""
    cycle = []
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
                cycle.append((px, py, c))
    return cycle


def verify_solution(inst, solution):
    """Prüft alle Spielregeln und gibt Liste der Verletzungen zurück."""
    violations = []

    for y in range(inst.HEIGHT):
        for x in range(inst.WIDTH):
            if (x, y) not in solution:
                violations.append(f"  Zelle ({x},{y}) hat keine Farbe")
            elif solution[(x, y)] < 0:
                violations.append(f"  Zelle ({x},{y}) MEHRERE Farben gesetzt")

    for c, pts in inst.ENDPOINTS.items():
        for (x, y) in pts:
            if solution.get((x, y)) != c:
                violations.append(
                    f"  Endpunkt ({x},{y}) sollte Farbe {c} haben, "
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
                f"  {kind} ({x},{y}) Farbe {c}: {same} gleichfarbige "
                f"Nachbarn, erwartet {expected}")

    cycles = find_cycles(inst, solution)
    if cycles:
        violations.append(f"  Zyklus erkannt ({len(cycles)} Zellen): {cycles}")

    return violations


def _solve_once(inst, Q, iter_seed, sa_reads, sa_sweeps,
                tabu_reads, tabu_timeout_ms):
    """Ein Solve-Pass: SA + Tabu → SteepestDescent-Polish."""
    bqm = dimod.BinaryQuadraticModel.from_qubo(Q)
    for c, pts in inst.ENDPOINTS.items():
        for (x, y) in pts:
            v = inst.variable_index(x, y, c)
            if v in bqm.variables:
                bqm.fix_variable(v, 1)
            for c2 in range(inst.NUM_COLORS):
                if c2 != c:
                    v2 = inst.variable_index(x, y, c2)
                    if v2 in bqm.variables:
                        bqm.fix_variable(v2, 0)

    sa_set = SimulatedAnnealingSampler().sample(
        bqm, num_reads=sa_reads, num_sweeps=sa_sweeps, seed=iter_seed)
    tabu_set = TabuSampler().sample(
        bqm, num_reads=tabu_reads, timeout=tabu_timeout_ms, seed=iter_seed)
    combined = dimod.concatenate([sa_set, tabu_set])
    sampleset = SteepestDescentSolver().sample(bqm, initial_states=combined)
    best = sampleset.first

    solution = {}
    for y in range(inst.HEIGHT):
        for x in range(inst.WIDTH):
            for c in range(inst.NUM_COLORS):
                v = inst.variable_index(x, y, c)
                if best.sample.get(v, 0) == 1:
                    if (x, y) in solution:
                        solution[(x, y)] = -1
                    else:
                        solution[(x, y)] = c
    for c, pts in inst.ENDPOINTS.items():
        for (x, y) in pts:
            solution[(x, y)] = c

    return best, sampleset, solution, len(bqm.variables), len(bqm.quadratic)


def solve_sa(inst, num_runs=4, sa_reads=600, sa_sweeps=3000,
             tabu_reads=5, tabu_timeout_ms=1500,
             seed=42, A=50.0, B=20.0, M=300.0):
    """Multi-Seed Best-of-K SA + Tabu + Polish. Kein CEGAR-Stacking.
    K unabhängige Cold-Start-Solves; gewinnt Lösung mit (a) wenigsten
    Zyklus-Zellen, (b) bei Gleichstand niedrigster Energie. Bricht früh
    ab, sobald 0 Zyklen erreicht.
    1:1 auf QA übertragbar (SimulatedAnnealingSampler → DWaveSampler)."""
    print("QUBO wird gebaut...")
    Q, _ = build_qubo(inst, encoding="cell", A=A, B=B, M=M)
    print(f"  Initial: {len(Q)} Terme")

    start = time.time()
    best_solution = None
    best_energy = None
    best_sampleset = None
    best_cycles = None

    for k in range(1, num_runs + 1):
        run_seed = seed + k * 17
        best, sampleset, solution, nv, nq = _solve_once(
            inst, Q, run_seed, sa_reads, sa_sweeps,
            tabu_reads, tabu_timeout_ms)
        cycles = find_cycles(inst, solution)
        elapsed = time.time() - start
        print(f"[Run {k}/{num_runs}] BQM: {nv} Vars, {nq} Terme | "
              f"E={best.energy:.0f}, Zyklen: {len(cycles)} ({elapsed:.1f}s)")

        if (best_cycles is None or len(cycles) < best_cycles or
                (len(cycles) == best_cycles and best.energy < best_energy)):
            best_solution = solution
            best_energy = best.energy
            best_sampleset = sampleset
            best_cycles = len(cycles)

        if not cycles:
            print(f"\n✓ Zyklenfreie Lösung in Run {k} ({elapsed:.2f}s)")
            return solution, elapsed, best.energy, sampleset

    elapsed = time.time() - start
    print(f"\n✗ Keine zyklenfreie Lösung in {num_runs} Runs — beste: "
          f"{best_cycles} Zyklus-Zellen, E={best_energy:.0f} ({elapsed:.2f}s)")
    return best_solution, elapsed, best_energy, best_sampleset


if __name__ == "__main__":
    INSTANCE = sys.argv[1] if len(sys.argv) > 1 else "5x5/normal/v1"
    inst = load_instance(INSTANCE)
    print(f"Instanz: {INSTANCE} ({inst.WIDTH}x{inst.HEIGHT}, "
          f"{inst.NUM_COLORS} Farben)\n")
    solution, elapsed, energy, sampleset = solve_sa(inst)

    print(f"\nBeste Energie: {energy:.2f}")
    print(f"Zeit: {elapsed:.4f} Sekunden\n")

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
    violations = verify_solution(inst, solution)
    if not violations:
        print("✓ Lösung ist regelkonform.")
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
        title=f"SA-Solver auf {INSTANCE} — E={energy:.0f}  {status}"
    )
