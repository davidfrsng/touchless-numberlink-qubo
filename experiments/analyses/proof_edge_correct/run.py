"""proof_edge_correct - zeigt (klassisch, 0 QPU), dass das Edge-Encoding auf
echten Flow-Free-Instanzen KEINE ungueltige Loesung als energetisch optimal
zulaesst, d.h. sein Grundzustand exakt aus gueltigen Loesungen besteht.

Hintergrund: das Edge-Encoding ist formal eine Relaxation - H_deg zaehlt nur
aktive Kanten, nicht gleichfarbige Nachbarzellen, sodass sich gleichfarbige
Zellen ohne aktive Kante "beruehren" koennten (Grad-Verstoss bei Energie =
theo_min). Diese Entartung braucht aber freien Platz (Slack), den eine
flow-typische Instanz (Slack ~ 0, keine Selbstberuehrung) nicht bietet.

Vermutung (Theorem-Kandidat): Auf einer flow-typischen Flow-Free-Instanz
(die per Konstruktion keine Selbstberuehrung/Zyklen zulaesst) ist der
Edge-Grundzustand exakt = die gueltigen Loesungen.

Methode pro Instanz (0 QPU, CPU):
  1. SAT-Check (unloesbare uebersprungen) + Preprocessing-Filter.
  2. Edge-QUBO bauen (Basis, ohne CEGAR), theo_min via SAT-Referenz.
  3. Simulated Annealing sammelt Samples; jeder Read mit Energie <= theo_min+eps
     (= Grundzustand) wird per solution_verifier geprueft.
  4. Eine Instanz ist "exakt", wenn KEIN Grundzustands-Read ungueltig ist.

Zwei Instanzen sind ausgeschlossen, weil sie NICHT aus dem Flow-Free-Spiel
stammen (kuenstlich/unterbestimmt erzeugt): 5x5/normal/v20 (3 Farben, versehentlich
reingerutscht) und 6x5/normal/v1 (Zyklus-Demo).

Caveat: SA-Sampling ist ein (sehr starker) empirischer Beleg, kein formaler
Beweis - "0 ungueltig gefunden" zeigt, dass eine ungueltige Grundzustands-Konfig
hoechstens extrem selten ist. Fuer kleine Instanzen waere eine erschoepfende
Enumeration der exakte Beweis.

Aufruf: python experiments/analyses/proof_edge_correct/run.py [--reads=1000] [--sweeps=1000]
"""
import sys
import json
import glob
import math
import time
import importlib.util
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC / "sat"))
sys.path.insert(0, str(SRC / "heuristics"))
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(ROOT / "experiments" / "analyses" / "solution_verifier"))

from qubo import build_bqm_fixed, reference_solution, theoretical_min_energy  # noqa: E402
from qubo.qubo_edge import reconstruct_edge  # noqa: E402
from preprocessing import (endpoint_color_filter, manhattan_distance_filter,  # noqa: E402
                           degree_consistency_filter)
from solution_verifier import verify  # noqa: E402
from sat_solver import solve_sat  # noqa: E402
from dwave.samplers import SimulatedAnnealingSampler  # noqa: E402

EPS = 1e-6
# Nicht aus dem Flow-Free-Spiel (kuenstlich/unterbestimmt) -> ausgeschlossen.
EXCLUDE = {"5x5/normal/v20", "6x5/normal/v1"}


def wilson(k, n, z=1.96):
    """Wilson-95%-CI fuer den Anteil k/n."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = (z / d) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, c - h), min(1.0, c + h))


def _load(path):
    spec = importlib.util.spec_from_file_location("inst", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_instance(path, reads, sweeps):
    """Returns dict with ground_state_reads, invalid_reads, exact (bool) or None
    if the instance is infeasible / has no classical reference."""
    inst = _load(path)
    if solve_sat(inst) is None:
        return None
    allowed = endpoint_color_filter(inst)
    allowed = manhattan_distance_filter(inst, allowed)
    allowed = degree_consistency_filter(inst, allowed)
    bqm = build_bqm_fixed(inst, encoding="edge", A=1, B=1, M=0, allowed=allowed)
    ref = reference_solution(inst)
    if ref is None:
        return None
    theo = theoretical_min_energy(bqm, inst, "edge", ref, allowed)
    ss = SimulatedAnnealingSampler().sample(bqm, num_reads=reads,
                                            num_sweeps=sweeps, seed=1)
    gs = invalid = 0
    for rec in ss.record:
        if rec.energy <= theo + EPS:
            gs += int(rec.num_occurrences)
            sol = reconstruct_edge(inst, dict(zip(ss.variables, rec.sample)),
                                   allowed)
            if verify(inst, sol):
                invalid += int(rec.num_occurrences)
    return {"ground_state_reads": gs, "invalid_reads": invalid,
            "reached_ground_state": gs > 0, "exact": invalid == 0}


def main():
    reads, sweeps = 1000, 1000
    for arg in sys.argv[1:]:
        if arg.startswith("--reads="):
            reads = int(arg.split("=")[1])
        elif arg.startswith("--sweeps="):
            sweeps = int(arg.split("=")[1])

    files = sorted(glob.glob(str(ROOT / "data" / "*" / "normal" / "v*.py")))
    rel = lambda p: "/".join(Path(p).parts[-3:])[:-3]  # noqa: E731  e.g. 5x5/normal/v1

    per = []
    t0 = time.time()
    print(f"proof_edge_correct: edge encoding, {reads} reads x {sweeps} sweeps, 0 QPU")
    print(f"excluded (not from the game): {sorted(EXCLUDE)}\n")
    for p in files:
        name = rel(p)
        if name in EXCLUDE:
            continue
        try:
            r = test_instance(p, reads, sweeps)
        except Exception as e:
            print(f"  [!] {name}: {type(e).__name__}")
            continue
        if r is None:
            continue
        per.append({"instance": name, **r})
        if not r["exact"]:
            print(f"  DEGENERATE: {name}  gs_reads={r['ground_state_reads']} "
                  f"invalid={r['invalid_reads']}")

    # Statistik nur ueber Instanzen, die den Grundzustand erreicht haben
    reached = [x for x in per if x["reached_ground_state"]]
    exact = [x for x in reached if x["exact"]]
    n, k = len(reached), len(exact)
    lo, hi = wilson(k, n)
    not_reached = [x["instance"] for x in per if not x["reached_ground_state"]]

    print(f"\nFlow-Free instances tested (ground state reached): {n}")
    print(f"  exact (no invalid ground-state config):          {k}/{n} "
          f"= {100*k/max(n,1):.1f}%   Wilson-95%-CI [{100*lo:.1f}%, {100*hi:.1f}%]")
    print(f"  degenerate:                                      {n-k}")
    print(f"  ground state not reached (inconclusive):         {len(not_reached)}")
    print(f"  wall: {time.time()-t0:.0f}s")

    out_dir = ROOT / "results" / "proof_edge_correct" / \
        datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "encoding": "edge", "reads": reads, "sweeps": sweeps,
        "excluded_not_from_game": sorted(EXCLUDE),
        "n_reached_ground_state": n, "n_exact": k,
        "exact_fraction": (k / n if n else None),
        "wilson_ci95": [lo, hi],
        "degenerate": [x["instance"] for x in reached if not x["exact"]],
        "ground_state_not_reached": not_reached,
        "per_instance": per,
    }
    with open(out_dir / "summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    print(f"\nsaved: {out_dir / 'summary.json'}")


if __name__ == "__main__":
    main()
