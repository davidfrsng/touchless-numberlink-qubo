"""SA-Solver-Experiment (konsolidiert): EINE run.py fuer alle Groessen.

Profil-basierte Konfiguration analog zur qa_solver/run.py. Sample-Loop
ruft solve() aus src/sa/sa_solver_easy.py, das jetzt den allowed-Filter
durchreicht (Preprocessing-Pipeline identisch zu QA).

WICHTIG fuer Vergleichbarkeit mit QA:
- Gleiche Filterung (endpoint+manhattan+degree_consistency)
- Gleiche A/B/M-Werte pro Encoding/Groesse wie qa_solver/run.py
- Gleiche Instanz-Kurzformen (4x4 -> data/4x4/normal/v1.py etc.)
- Gleiche summary.json-Struktur inkl. cycle_mode
- Gleiches Encoding-Unterverzeichnis im Result-Pfad
- CEGAR (cycle_mode=penalty): identische Logik wie QA - SA sampelt,
  Zyklen werden erkannt, No-Good ins QUBO, neu sampeln bis zyklenfrei
  oder cycle_max_iter erreicht

Aufruf:
  python run.py <instance_path|WxH> [num_reads=...] [--no-filter]
                [--qubo=cell|edge] (Default: edge)
                [--A=X] [--B=Y] [--M=Z] [--num_runs=N]
                [--num_sweeps=S] [--seed_base=N]
                [--cycles=none|penalty] (Default: penalty)
                [--cycle_max_iter=N] [--cycle_penalty=X]

  Kurzform "WxH" (z.B. "6x6") expandiert zu
  data/WxH/normal/<DEFAULT_INSTANCE_VERSION[WxH]>.py.

Outputs (in results/sa_solver/<size>/<encoding>/<timestamp>/):
  - sa_<instance>.png
  - summary.json
  - analysis.json
"""
import sys
import json
import time
import statistics
from datetime import datetime, date
from importlib.metadata import version, PackageNotFoundError
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC / "sa"))
sys.path.insert(0, str(SRC / "qa"))
sys.path.insert(0, str(SRC / "heuristics"))
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(ROOT / "experiments" / "analyses" / "solution_verifier"))

import dimod  # noqa: E402
from dwave.samplers import SimulatedAnnealingSampler  # noqa: E402
from sa_solver_easy import load_instance  # noqa: E402
from sa_solver import find_cycles  # noqa: E402
from qubo import (  # noqa: E402
    qubo_stats, build_qubo, build_bqm_fixed, reconstruct, add_cycle_penalty,
    qubo_cell, qubo_edge, DEFAULT_ENCODING, ENCODINGS)
from solution_verifier import verify  # noqa: E402
from visualize import draw_instance  # noqa: E402
from benchmark_stats import classify_violation  # noqa: E402
from analyze import analyze_runs  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter, filter_stats)


# Kurzform "WxH" als Instanz-Argument -> data/WxH/normal/<version>.py
# Identisch zu qa_solver/run.py damit dieselben Instanzen verglichen werden.
DEFAULT_INSTANCE_VERSION = {
    "4x4": "v1",
    "5x5": "v1",
    "6x6": "v4",
    "7x7": "v1",
    "8x8": "v1",
}


def _resolve_instance_arg(arg):
    if arg in DEFAULT_INSTANCE_VERSION:
        v = DEFAULT_INSTANCE_VERSION[arg]
        return str(ROOT / "data" / arg / "normal" / f"{v}.py")
    return arg


# A/B/M identisch zu qa_solver/run.py PROFILES, damit Energien auf
# derselben Skala liegen und direkt verglichen werden koennen.
PROFILES = {
    "cell": {
        "4x4": {
            "num_runs": 10, "num_reads": 2000, "num_sweeps": 8000,
            "A": 6.0, "B": 2.0, "M": 10.0, "seed_base": 42,
        },
        "5x5": {
            "num_runs": 10, "num_reads": 2000, "num_sweeps": 8000,
            "A": 6.0, "B": 2.0, "M": 10.0, "seed_base": 42,
        },
        "6x6": {
            "num_runs": 10, "num_reads": 2000, "num_sweeps": 8000,
            "A": 8.0, "B": 3.0, "M": 14.0, "seed_base": 42,
        },
        "7x7": {
            "num_runs": 10, "num_reads": 2000, "num_sweeps": 8000,
            "A": 9.0, "B": 3.0, "M": 18.0, "seed_base": 42,
        },
        "8x8": {
            "num_runs": 10, "num_reads": 2000, "num_sweeps": 8000,
            "A": 9.0, "B": 3.0, "M": 18.0, "seed_base": 42,
        },
    },
    "edge": {
        "4x4": {
            "num_runs": 10, "num_reads": 2000, "num_sweeps": 8000,
            "A": 6.0, "B": 6.0, "M": 0.0, "seed_base": 42,
        },
        "5x5": {
            "num_runs": 10, "num_reads": 2000, "num_sweeps": 8000,
            "A": 6.0, "B": 6.0, "M": 0.0, "seed_base": 42,
        },
        "6x6": {
            "num_runs": 10, "num_reads": 2000, "num_sweeps": 8000,
            "A": 8.0, "B": 8.0, "M": 0.0, "seed_base": 42,
        },
        "7x7": {
            "num_runs": 10, "num_reads": 2000, "num_sweeps": 8000,
            "A": 8.0, "B": 8.0, "M": 0.0, "seed_base": 42,
        },
        "8x8": {
            "num_runs": 10, "num_reads": 2000, "num_sweeps": 8000,
            "A": 8.0, "B": 8.0, "M": 0.0, "seed_base": 42,
        },
    },
}

DEFAULT_PROFILE = {
    "cell": {
        "num_runs": 10, "num_reads": 2000, "num_sweeps": 8000,
        "A": 6.0, "B": 2.0, "M": 10.0, "seed_base": 42,
    },
    "edge": {
        "num_runs": 10, "num_reads": 2000, "num_sweeps": 8000,
        "A": 6.0, "B": 6.0, "M": 0.0, "seed_base": 42,
    },
}


def _lib_version(pkg):
    try:
        return version(pkg)
    except PackageNotFoundError:
        return None


def _coerce(orig, value):
    if isinstance(orig, bool):
        return value.lower() in ("true", "1", "yes")
    if isinstance(orig, int) and not isinstance(orig, bool):
        return int(value)
    if isinstance(orig, float):
        return float(value)
    return value


def _parse_cli(argv):
    use_filter = True
    overrides = {}
    positional = []
    for a in argv:
        if a == "--no-filter":
            use_filter = False
        elif a.startswith("--") and "=" in a:
            k, v = a[2:].split("=", 1)
            overrides[k] = v
        else:
            positional.append(a)
    return use_filter, overrides, positional


def _categorize_violations(violations):
    cats = {"coverage": 0, "endpoint": 0, "degree": 0, "cycle": 0, "other": 0}
    for v in violations:
        k = classify_violation(v)
        cats[k] = cats.get(k, 0) + 1
    return cats


# --- CEGAR-Hilfsfunktionen (identisch zu qa_solver/run.py) ---

def _cycle_components(inst, cycles):
    """Zerlegt Zyklus-Zellen in zusammenhaengende Komponenten gleicher Farbe.
    Jede Komponente bekommt ein eigenes No-Good."""
    remaining = set(cycles)
    components = []
    while remaining:
        x0, y0, c = remaining.pop()
        comp = [(x0, y0, c)]
        stack = [(x0, y0)]
        while stack:
            cx, cy = stack.pop()
            for (nx, ny) in inst.neighbors(cx, cy):
                if (nx, ny, c) in remaining:
                    remaining.discard((nx, ny, c))
                    comp.append((nx, ny, c))
                    stack.append((nx, ny))
        components.append(comp)
    return components


def _cycle_no_good_vars(inst, encoding, comp, sample, var_of):
    """Variablen-IDs die diesen Zyklus beschreiben (fuer No-Good-Penalty).
    cell: Zell-Variablen. edge: aktive Kanten-Variablen entlang des Zyklus."""
    if encoding == "cell":
        return [inst.variable_index(x, y, c) for (x, y, c) in comp]
    WIDTH = inst.WIDTH
    c = comp[0][2]
    comp_cells = {(x, y) for (x, y, _c) in comp}
    vids = []
    for (x, y, _c) in comp:
        a_idx = y * WIDTH + x
        for (nx, ny) in inst.neighbors(x, y):
            if (nx, ny) not in comp_cells:
                continue
            b_idx = ny * WIDTH + nx
            if b_idx <= a_idx:
                continue
            vid = var_of.get((a_idx, b_idx, c))
            if vid is not None and sample.get(vid, 0) == 1:
                vids.append(vid)
    return vids


def _solve_run_cegar_sa(inst, encoding, A, B, M, allowed,
                         num_reads, num_sweeps, seed,
                         cycle_penalty, max_iter):
    """CEGAR fuer SA (analog zu _solve_run_penalty in qa_solver/run.py):
    SA sampelt -> find_cycles -> add_cycle_penalty ins QUBO -> neu sampeln,
    bis zyklenfrei oder max_iter erreicht."""
    Q, next_aux = build_qubo(inst, encoding=encoding, A=A, B=B, M=M,
                             allowed=allowed)
    var_of = (qubo_edge.enumerate_edge_vars(inst, allowed)
              if encoding == "edge" else None)

    res = None
    it = 0
    for it in range(1, max_iter + 1):
        bqm_p = dimod.BinaryQuadraticModel.from_qubo(Q)
        if encoding == "cell":
            qubo_cell.fix_endpoints_cell(bqm_p, inst)

        sampleset = SimulatedAnnealingSampler().sample(
            bqm_p, num_reads=num_reads, num_sweeps=num_sweeps,
            seed=seed + it)
        best = sampleset.first
        sample = dict(best.sample)
        solution = reconstruct(inst, sample, encoding=encoding, allowed=allowed)

        cycles = find_cycles(inst, solution)
        if not cycles:
            break

        added = False
        for comp in _cycle_components(inst, cycles):
            vids = _cycle_no_good_vars(inst, encoding, comp, sample, var_of)
            if vids:
                add_cycle_penalty(Q, vids, next_aux, cycle_penalty)
                added = True
        if not added:
            break

    return {
        "energy": float(best.energy),
        "sample": sample,
        "solution": solution,
        "cycle_iterations": it,
    }


def main():
    use_filter, overrides, positional = _parse_cli(sys.argv[1:])
    if not positional:
        print("Aufruf: python run.py <instance_path|WxH> [num_reads=...] "
              "[--no-filter] [--KEY=VALUE ...]")
        sys.exit(1)

    inst_arg = _resolve_instance_arg(positional[0])
    instance_version = Path(inst_arg).stem

    encoding = overrides.pop("qubo", DEFAULT_ENCODING)
    if encoding not in ENCODINGS:
        print(f"[X] Unbekanntes --qubo={encoding} (erlaubt: {ENCODINGS})")
        sys.exit(1)

    cycle_mode = overrides.pop("cycles", "penalty")
    if cycle_mode not in ("none", "penalty"):
        print(f"[X] Unbekanntes --cycles={cycle_mode} (erlaubt: none, penalty)")
        sys.exit(1)
    cycle_max_iter = int(overrides.pop("cycle_max_iter", 5))
    _cp = overrides.pop("cycle_penalty", None)
    cycle_penalty = float(_cp) if _cp is not None else None

    inst = load_instance(inst_arg)
    size = f"{inst.WIDTH}x{inst.HEIGHT}"

    enc_profiles = PROFILES[encoding]
    if size in enc_profiles:
        profile = dict(enc_profiles[size])
        profile_source = f"{encoding}/{size}"
    else:
        profile = dict(DEFAULT_PROFILE[encoding])
        profile_source = f"DEFAULT_PROFILE[{encoding}] (kein Eintrag fuer {size})"

    if len(positional) > 1:
        profile["num_reads"] = int(positional[1])

    unknown = []
    for k, v in overrides.items():
        if k in profile:
            profile[k] = _coerce(profile[k], v)
        else:
            unknown.append(k)
    for k in unknown:
        print(f"[!] Unbekannter Override-Key --{k} (ignoriert)")

    A = profile["A"]
    B = profile["B"]
    M = profile["M"]
    NUM_RUNS = profile["num_runs"]
    NUM_READS = profile["num_reads"]
    NUM_SWEEPS = profile["num_sweeps"]
    SEED_BASE = profile["seed_base"]
    CYCLE_PENALTY = cycle_penalty if cycle_penalty is not None else A

    RESULTS_DIR = ROOT / "results" / "sa_solver" / size / instance_version / encoding
    RUN_DIR = RESULTS_DIR / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    RUN_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Instanz: {inst_arg} ({size}, {inst.NUM_COLORS} Farben)")
    print(f"Output:  {RUN_DIR}")
    print(f"Profil:  {profile_source}")
    if overrides:
        print(f"Overrides: "
              f"{ {k: v for k, v in overrides.items() if k not in unknown} }")
    print(f"Encoding: {encoding}")
    print(f"Penalty: A={A}, B={B}, M={M}")
    print(f"SA:      num_reads={NUM_READS}, num_sweeps={NUM_SWEEPS}, "
          f"num_runs={NUM_RUNS}, seed_base={SEED_BASE}")
    if cycle_mode == "penalty":
        print(f"Cycles:  penalty (max_iter={cycle_max_iter}, "
              f"penalty={CYCLE_PENALTY})")
    else:
        print("Cycles:  none")

    if use_filter:
        allowed = endpoint_color_filter(inst)
        allowed = manhattan_distance_filter(inst, allowed)
        allowed = degree_consistency_filter(inst, allowed)
        fstats = filter_stats(inst, allowed)
        print(f"Filter:  endpoint+manhattan+degree_consistency "
              f"({fstats['n_variables_before']} -> "
              f"{fstats['n_variables_after']} Vars, "
              f"Suchraum {fstats['search_space_before']:.2e} -> "
              f"{fstats['search_space_after']:.2e})")
    else:
        allowed = None
        fstats = None
        print("Filter:  deaktiviert (--no-filter)")

    qstats = qubo_stats(inst, encoding=encoding, A=A, B=B, M=M,
                        allowed=allowed)
    bqm = build_bqm_fixed(inst, encoding=encoding, A=A, B=B, M=M,
                          allowed=allowed)
    print(f"QUBO:    {len(bqm.variables)} Variablen, "
          f"{len(bqm.quadratic)} quadratische Terme")

    runs = []
    best_energy = float("inf")
    best_solution = None
    best_violations = []
    t_start = time.time()

    for r in range(NUM_RUNS):
        run_seed = SEED_BASE + r
        t0 = time.time()

        if cycle_mode == "penalty":
            res = _solve_run_cegar_sa(
                inst, encoding, A, B, M, allowed,
                NUM_READS, NUM_SWEEPS, run_seed,
                CYCLE_PENALTY, cycle_max_iter)
        else:
            bqm = dimod.BinaryQuadraticModel.from_qubo(
                build_qubo(inst, encoding=encoding, A=A, B=B, M=M,
                           allowed=allowed)[0])
            if encoding == "cell":
                qubo_cell.fix_endpoints_cell(bqm, inst)
            ss = SimulatedAnnealingSampler().sample(
                bqm, num_reads=NUM_READS, num_sweeps=NUM_SWEEPS, seed=run_seed)
            best = ss.first
            res = {
                "energy": float(best.energy),
                "sample": dict(best.sample),
                "solution": reconstruct(inst, dict(best.sample),
                                        encoding=encoding, allowed=allowed),
                "cycle_iterations": None,
            }

        wall = time.time() - t0
        solution = res["solution"]
        energy = res["energy"]
        cycle_iters = res["cycle_iterations"]

        violations = verify(inst, solution)
        cats = _categorize_violations(violations)
        valid = len(violations) == 0
        star = " ★" if energy < best_energy else "  "
        if valid:
            marker = "OK"
        else:
            marker = (f"{len(violations)}V: "
                      f"cov={cats['coverage']} ep={cats['endpoint']} "
                      f"deg={cats['degree']} cyc={cats['cycle']}")
        extra = f"  cyc_iter={cycle_iters}" if cycle_iters is not None else ""
        print(f"  Run {r+1:>3}/{NUM_RUNS}  E={energy:>8.0f}{star}  "
              f"wall={wall:>5.1f}s  [{marker}]{extra}")

        runs.append({
            "run_index": r + 1,
            "seed": run_seed,
            "energy": energy,
            "wall_seconds": wall,
            "qpu_access_us": 0,
            "chain_break_fraction_best": 0.0,
            "chain_break_fraction_mean": 0.0,
            "chain_break_fraction_max": 0.0,
            "num_reads_effective": NUM_READS,
            "valid": valid,
            "n_violations": len(violations),
            "violation_categories": cats,
            "cycle_iterations": cycle_iters,
            "repaired_by_sat": False,
        })

        if energy < best_energy:
            best_energy = energy
            best_solution = solution
            best_violations = violations

    total_wall = time.time() - t_start
    valid_runs = sum(1 for r in runs if r["valid"])
    mean_energy = statistics.mean(r["energy"] for r in runs)
    status = ("OK" if not best_violations
              else f"X {len(best_violations)} Verstoesse")

    print()
    print(f"  Beste Energie:  {best_energy:.2f}  "
          f"(Mittel {mean_energy:.2f})")
    print(f"  Erfolgsrate:    {valid_runs}/{NUM_RUNS} "
          f"= {valid_runs/NUM_RUNS*100:.1f}%")
    print(f"  Wall gesamt:    {total_wall:.2f} s")

    safe = Path(inst_arg).stem
    out = RUN_DIR / f"sa_{safe}.png"
    draw_instance(
        inst=inst,
        solution=best_solution,
        title=(f"SA auf {inst_arg} - best E={best_energy:.0f}  "
               f"({valid_runs}/{NUM_RUNS} OK)  [{status}]"),
        out_path=str(out),
        show=False,
    )

    techniques = ["SimulatedAnnealing"]
    if cycle_mode == "penalty":
        techniques.append("add_cycle_penalty (CEGAR-SA)")
    if use_filter:
        techniques.append("preprocessing_filter")

    summary = {
        "metadata": {
            "experiment_name": f"sa_{safe}",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "solver": "SimulatedAnnealing",
            "library": "dwave-samplers",
            "library_version": _lib_version("dwave-samplers"),
            "encoding": encoding,
            "source_module": "experiments/analyses/sa_solver/run.py",
            "profile_size": size,
            "profile_source": profile_source,
            "overrides_applied": {
                k: overrides[k] for k in overrides if k not in unknown},
            "techniques": techniques,
        },
        "instance": {
            "name": safe,
            "grid_width": inst.WIDTH,
            "grid_height": inst.HEIGHT,
            "num_colors": inst.NUM_COLORS,
            "num_cells": inst.WIDTH * inst.HEIGHT,
            "num_endpoints": qstats["num_endpoints"],
            "num_free_cells": qstats["num_free_cells"],
            "source": str(inst_arg),
        },
        "qubo": {
            "num_logical_variables": qstats["num_logical_variables"],
            "num_logical_variables_used":
                qstats.get("num_logical_variables_used"),
            "num_aux_variables": qstats["num_aux_variables"],
            "num_total_variables": qstats["num_total_variables"],
            "num_quadratic_terms": qstats["num_quadratic_terms"],
            "num_linear_terms": qstats["num_linear_terms"],
            "qubo_density": qstats["qubo_density"],
        },
        "preprocessing": {
            "filter_used": use_filter,
            "filter_type": (
                "endpoint+manhattan+degree_consistency"
                if use_filter else None),
            "n_variables_before":
                fstats["n_variables_before"] if fstats else None,
            "n_variables_after":
                fstats["n_variables_after"] if fstats else None,
            "reduction_factor":
                fstats["reduction_factor"] if fstats else 1.0,
            "search_space_before":
                fstats["search_space_before"] if fstats else None,
            "search_space_after":
                fstats["search_space_after"] if fstats else None,
        },
        "hyperparameters": {
            "A": A, "B": B, "M": M,
            "num_reads": NUM_READS,
            "num_sweeps": NUM_SWEEPS,
            "num_runs": NUM_RUNS,
            "seed_base": SEED_BASE,
            "cycle_mode": cycle_mode,
            "cycle_max_iter": (cycle_max_iter if cycle_mode == "penalty"
                               else None),
            "cycle_penalty": (CYCLE_PENALTY if cycle_mode == "penalty"
                              else None),
        },
        "aggregate": {
            "best_energy": best_energy,
            "mean_energy": mean_energy,
            "valid_runs": valid_runs,
            "total_runs": NUM_RUNS,
            "success_rate": valid_runs / NUM_RUNS,
            "total_wall_seconds": total_wall,
            "mean_wall_seconds": total_wall / NUM_RUNS,
        },
        "per_run": runs,
        "best_solution": {
            f"{x},{y}": int(c) for (x, y), c in best_solution.items()
        },
        "best_violations": best_violations,
    }
    (RUN_DIR / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")

    analysis = analyze_runs(runs, best_energy)
    (RUN_DIR / "analysis.json").write_text(
        json.dumps(analysis, indent=2), encoding="utf-8")

    print(f"\nGespeichert: {out}")
    print(f"Summary:     {RUN_DIR / 'summary.json'}")
    print(f"Analysis:    {RUN_DIR / 'analysis.json'}")


if __name__ == "__main__":
    main()
