"""Demonstrator - proof of concept for the Flow-Free QUBO thesis.

Solves ONE selected Flow-Free instance with all three solvers of the thesis,
under the tuned parameters, and shows that they all reach the same solution:

  1. SAT  - solve_sat            (Glucose3 + CEGAR), exact reference     -> 1 run
  2. SA   - solve_run_cegar_sa   (Simulated Annealing + CEGAR)          -> 10 runs
  3. QA   - solve_run_penalty_resilient  (Quantum Annealing, D-Wave QPU) -> 10 runs

No logic is re-implemented: this file only ORCHESTRATES the project's own
modules in ../src (exactly the code used for the thesis experiments).

Usage
-----
    python run.py                       # 4x4 instance, cell encoding (defaults)
    python run.py --instance 7x7        # pick the instance (4x4 | 5x5 | 7x7)
                                        # 6x5 exists too, see README
    python run.py --encoding edge       # pick the encoding (cell | edge)
    python run.py --cegar               # enable cycle handling (off by default)

The D-Wave token is read from ../.env (key DWAVE_API_TOKEN). WITHOUT a token
the demonstrator still runs SAT and SA; QA is skipped with a note.

Output  (results/<timestamp>/)
------------------------------
  sat_summary.json / sa_summary.json / qa_summary.json   (one per solver)
  demonstrator_<instance>_<encoding>.png                 (SAT | SA | QA panels)
"""
import sys
import os
import json
import time
import argparse
import contextlib
import statistics
from functools import partial
from datetime import datetime, date
from pathlib import Path


@contextlib.contextmanager
def _quiet():
    """Silence a called module's own stdout (the SAT solver prints in German)."""
    with open(os.devnull, "w") as devnull:
        old = sys.stdout
        sys.stdout = devnull
        try:
            yield
        finally:
            sys.stdout = old

# --- make the project's own modules importable (no re-implementation) --------
HERE = Path(__file__).resolve().parent            # Demonstrator/
ROOT = HERE.parent                                 # flowfree-qubo/
SRC = ROOT / "src"
for _p in ("sa", "sat", "qa", "heuristics"):
    sys.path.insert(0, str(SRC / _p))
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(ROOT / "experiments" / "solution_verifier"))

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from sa_solver_easy import load_instance                              # noqa: E402
from sat_solver import solve_sat                                      # noqa: E402
from cegar_sa import solve_run_cegar_sa                               # noqa: E402
from sampling import solve_run_penalty_resilient                      # noqa: E402
from qubo import (qubo_stats, build_bqm_fixed,                        # noqa: E402
                  theoretical_min_energy, reference_solution)
from qubo.qubo_edge import active_edges_for_plot                      # noqa: E402
from preprocessing import (endpoint_color_filter,                     # noqa: E402
                           manhattan_distance_filter,
                           degree_consistency_filter, filter_stats)
from solution_verifier import verify                                  # noqa: E402
from benchmark_stats import categorize_violations                     # noqa: E402
from analyze import analyze_runs                                      # noqa: E402
from experiment_utils import lib_version                              # noqa: E402
from visualize import _draw_on_ax                                     # noqa: E402

# ----------------------------------------------------------------------------
# Fixed configuration
# ----------------------------------------------------------------------------
SOLVER_NAME = "Advantage2_system1"
# QA embedding: fixed seed 7 -> yields max_chain = 3 on the 7x7 instance, the
# same low-chain embedding reported in the thesis (seed 42 gives a worse chain).
EMBEDDING_SEED = 7
SEED_BASE = 42
CYCLE_MAX_ITER = 5
SA_RUNS = 10
QA_RUNS = 10

# The selectable instances (copied into ./data). 5x5 and 7x7 are taken from the
# Flow Free game; the 4x4 baseline and the 6x5 are hand-built, the latter only
# to show that the CEGAR cycle handling works (see README).
INSTANCES = {
    "4x4": HERE / "data" / "4x4.py",
    "5x5": HERE / "data" / "5x5.py",
    "7x7": HERE / "data" / "7x7.py",
    "6x5": HERE / "data" / "6x5.py",
}

# Tuned parameters per encoding (from the thesis, Table "all tuning"). The edge
# encoding runs at 400 us instead of the 200 us of the tuning table, exactly as
# in the limitations experiment of the thesis: the annealing-time sweep shows a
# higher success rate and a lower TTS for edge at longer schedules, and 400 us
# is the setting under which the 7x7 instance was solved.
TUNED = {
    "cell": {"A": 2.0, "B": 1.0, "M": 4.0, "sa_reads": 31, "sa_sweeps": 32000,
             "cs": 1.2, "anneal_us": 200, "qa_reads": 250},
    "edge": {"A": 1.0, "B": 1.0, "M": 0.0, "sa_reads": 31, "sa_sweeps": 32000,
             "cs": 1.6, "anneal_us": 400, "qa_reads": 250},
}


def get_token():
    t = os.environ.get("DWAVE_API_TOKEN")
    return t if (t and t != "PUT_YOUR_TOKEN_HERE") else None


def _run_record(r, seed, energy, wall, solution, inst, qpu_us=0,
                cbf=(0.0, 0.0, 0.0), num_reads_eff=None, cycle_iters=None):
    """Per-run dict in the analyze_runs schema (cbf/qpu = 0 for SA)."""
    viol = verify(inst, solution)
    return {
        "run_index": r, "seed": seed, "energy": energy, "wall_seconds": wall,
        "qpu_access_us": qpu_us,
        "chain_break_fraction_best": cbf[0],
        "chain_break_fraction_mean": cbf[1],
        "chain_break_fraction_max": cbf[2],
        "num_reads_effective": num_reads_eff,
        "valid": len(viol) == 0, "n_violations": len(viol),
        "violation_categories": categorize_violations(viol),
        "cycle_iterations": cycle_iters, "repaired_by_sat": False,
    }, viol


def _viol_tag(rec):
    """Konsolen-Label: OK oder Anzahl Verletzungen aufgeschluesselt nach Kategorie.

    "endpoint" wird nicht gezeigt, weil es strukturell immer 0 ist: das Cell-
    Encoding fixiert die Endpunkt-Variablen vor dem Sampling (fix_endpoints_cell),
    das Edge-Encoding setzt die Endpunkte beim Dekodieren zuletzt auf ihre Farbe
    (reconstruct_edge). Die JSON-Summary fuehrt die Kategorie weiterhin mit.
    """
    if rec["valid"]:
        return "OK"
    c = rec["violation_categories"]
    return (f"{rec['n_violations']}V[cov={c['coverage']} "
            f"deg={c['degree']} cyc={c['cycle']}]")


def _aggregate(runs):
    valid = sum(1 for r in runs if r["valid"])
    return {
        "best_energy": min(r["energy"] for r in runs),
        "mean_energy": statistics.mean(r["energy"] for r in runs),
        "valid_runs": valid, "total_runs": len(runs),
        "success_rate": valid / len(runs),
        "total_wall_seconds": sum(r["wall_seconds"] for r in runs),
        "total_qpu_us": sum(r["qpu_access_us"] for r in runs),
    }


def _best_display(runs_sols):
    """Pick the solution to display: a VALID one with lowest energy, else the
    lowest-energy invalid one. runs_sols: list of (energy, valid, solution,
    sample). The raw sample is carried along so the edge encoding can be drawn
    from its ACTIVE edges (see active_edges_for_plot)."""
    best = None
    for e, valid, sol, sample in runs_sols:
        key = (0 if valid else 1, e)
        if best is None or key < best[0]:
            best = (key, e, valid, sol, sample)
    return best[1], best[2], best[3], best[4]   # energy, valid, solution, sample


def main():
    ap = argparse.ArgumentParser(description="Flow-Free QUBO demonstrator.")
    ap.add_argument("--instance", choices=list(INSTANCES), default="4x4",
                    help="which instance to solve (default: 4x4)")
    ap.add_argument("--encoding", choices=["cell", "edge"], default="cell",
                    help="QUBO encoding (default: cell)")
    ap.add_argument("--cegar", action="store_true",
                    help="enable CEGAR cycle handling (off by default): "
                         "resample and add a no-good term per detected cycle")
    args = ap.parse_args()

    # CEGAR off == a single sample per run, i.e. the base QUBO is never expanded.
    cycle_max_iter = CYCLE_MAX_ITER if args.cegar else 1
    # Solver labels must not claim CEGAR when the flag is off. SAT is exempt:
    # its cycle refinement always runs, it is the exact reference.
    cegar_tag = " + CEGAR" if args.cegar else ""

    encoding = args.encoding
    s = TUNED[encoding]
    A, B, M = s["A"], s["B"], s["M"]
    inst_path = INSTANCES[args.instance]
    inst = load_instance(str(inst_path))
    size = f"{inst.WIDTH}x{inst.HEIGHT}"

    run_dir = HERE / "results" / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    run_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 64)
    print(f"  Demonstrator - instance {args.instance} ({size}, "
          f"{inst.NUM_COLORS} colors), encoding {encoding}")
    print(f"  Penalties A={A:.0f} B={B:.0f} M={M:.0f}   "
          f"CEGAR: {'on (max %d iter)' % cycle_max_iter if args.cegar else 'off'}")
    print(f"  Output: {run_dir}")
    print("=" * 64)

    # --- preprocessing (identical filter for all solvers) -------------------
    allowed = endpoint_color_filter(inst)
    allowed = manhattan_distance_filter(inst, allowed)
    allowed = degree_consistency_filter(inst, allowed)
    fstats = filter_stats(inst, allowed)
    print(f"Filter:   {fstats['n_variables_before']} -> "
          f"{fstats['n_variables_after']} variables")

    # --- QUBO + theoretical minimum energy (SAT reference) ------------------
    qstats = qubo_stats(inst, encoding=encoding, A=A, B=B, M=M, allowed=allowed)
    bqm = build_bqm_fixed(inst, encoding=encoding, A=A, B=B, M=M, allowed=allowed)
    print(f"QUBO:     {len(bqm.variables)} variables, "
          f"{len(bqm.quadratic)} quadratic terms")
    with _quiet():
        ref_sol = reference_solution(inst)
    theo_min = (theoretical_min_energy(bqm, inst, encoding, ref_sol, allowed)
                if ref_sol is not None else None)
    print(f"Target E: {theo_min} (QUBO ground state)\n")

    context = {
        "instance": {
            "name": args.instance, "source": str(inst_path),
            "grid_width": inst.WIDTH, "grid_height": inst.HEIGHT,
            "num_colors": inst.NUM_COLORS, "num_cells": inst.WIDTH * inst.HEIGHT,
            "num_endpoints": qstats["num_endpoints"],
            "num_free_cells": qstats["num_free_cells"],
        },
        "encoding": encoding,
        "penalties": {"A": A, "B": B, "M": M},
        "qubo": {
            "num_logical_variables": qstats["num_logical_variables"],
            "num_aux_variables": qstats["num_aux_variables"],
            "num_total_variables": qstats["num_total_variables"],
            "num_quadratic_terms": qstats["num_quadratic_terms"],
            "qubo_density": qstats["qubo_density"],
            "num_variables_after_fixing": len(bqm.variables),
        },
        "preprocessing": {
            "filter_type": "endpoint+manhattan+degree_consistency",
            "n_variables_before": fstats["n_variables_before"],
            "n_variables_after": fstats["n_variables_after"],
            "reduction_factor": fstats["reduction_factor"],
        },
        "theoretical_min_energy": theo_min,
        "cycle_handling": {"mode": "penalty (CEGAR)" if args.cegar
                           else "none (cycle handling disabled)",
                           "cycle_max_iter": cycle_max_iter, "cycle_penalty": A},
    }

    def write_summary(name, solver_block):
        summary = {
            "metadata": {
                "experiment_name": "demonstrator",
                "description": "Proof of concept: one instance solved by SAT, "
                               "SA and QA under the tuned parameters.",
                "date": str(date.today()),
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "source_module": "Demonstrator/run.py",
                "libraries": {"dwave-system": lib_version("dwave-system"),
                              "dwave-samplers": lib_version("dwave-samplers")},
            },
            **context, **solver_block,
        }
        (run_dir / name).write_text(json.dumps(summary, indent=2),
                                    encoding="utf-8")

    panels = {}   # solver -> (solution|None, subtitle)

    # ---------------------------------------------------------------- 1. SAT
    print("[1/3] SAT (Glucose3 + CEGAR)...")
    t0 = time.time()
    with _quiet():
        # Same preprocessing filter as SA and QA: the filter is sound, so it
        # only shrinks the search space and never changes solvability.
        sat_sol, sat_elapsed, sat_iters = solve_sat(inst, allowed=allowed)
    sat_wall = time.time() - t0
    sat_viol = verify(inst, sat_sol) if sat_sol else ["no solution"]
    sat_valid = not sat_viol
    print(f"      {sat_iters} CEGAR iter, {sat_elapsed*1000:.1f} ms, "
          f"{'valid' if sat_valid else 'INVALID'}")
    write_summary("sat_summary.json", {"solver": "SAT (Glucose3 + CEGAR)", "sat": {
        "cegar_iterations": sat_iters, "solve_seconds": sat_elapsed,
        "wall_seconds": sat_wall, "valid": sat_valid,
        "n_violations": 0 if sat_valid else len(sat_viol),
        "solution": ({f"{x},{y}": int(c) for (x, y), c in sat_sol.items()}
                     if sat_sol else None),
    }})
    panels["SAT"] = (sat_sol if sat_sol else None,
                     "Glucose3\n" + ("valid" if sat_valid else "invalid"),
                     None)

    # ----------------------------------------------------------------- 2. SA
    print(f"\n[2/3] SA ({SA_RUNS} runs, {s['sa_reads']}x{s['sa_sweeps']})...")
    sa_runs, sa_sols = [], []
    for r in range(SA_RUNS):
        seed = SEED_BASE + r
        t0 = time.time()
        res = solve_run_cegar_sa(inst, encoding, A, B, M, allowed,
                                 int(s["sa_reads"]), int(s["sa_sweeps"]),
                                 seed, A, cycle_max_iter)
        wall = time.time() - t0
        rec, _ = _run_record(r + 1, seed, res["energy"], wall,
                             res["solution"], inst,
                             num_reads_eff=res.get("num_reads_effective"),
                             cycle_iters=res.get("cycle_iterations"))
        sa_runs.append(rec)
        sa_sols.append((res["energy"], rec["valid"], res["solution"],
                        res.get("sample")))
        print(f"      Run {r+1:2d}/{SA_RUNS}  E={res['energy']:.0f}  "
              f"wall={wall:.1f}s  "
              f"[{_viol_tag(rec)}]")
    sa_best_e, sa_best_valid, sa_best_sol, sa_best_sample = _best_display(sa_sols)
    sa_agg = _aggregate(sa_runs)
    write_summary("sa_summary.json", {"solver": f"SimulatedAnnealing{cegar_tag}", "sa": {
        "hyperparameters": {"num_runs": SA_RUNS, "num_reads": int(s["sa_reads"]),
                            "num_sweeps": int(s["sa_sweeps"]),
                            "seed_base": SEED_BASE},
        # Reference for p_gs is the theoretical minimum, not the best energy
        # found - otherwise a run that never reaches the ground state still
        # reports p_gs > 0.
        "aggregate": sa_agg,
        "analysis": analyze_runs(sa_runs, theo_min if theo_min is not None
                                 else sa_agg["best_energy"]),
        "per_run": sa_runs,
        "best_solution": {f"{x},{y}": int(c) for (x, y), c in sa_best_sol.items()},
    }})
    panels["SA"] = (sa_best_sol,
                    f"E = {sa_best_e:.0f} (min {theo_min})\n"
                    f"{sa_agg['valid_runs']}/{SA_RUNS} valid",
                    sa_best_sample)

    # ----------------------------------------------------------------- 3. QA
    token = get_token()
    if not token:
        print("\n[3/3] QA skipped - no DWAVE_API_TOKEN found in ../.env.")
        panels["QA"] = (None, "skipped\n(no D-Wave token)", None)
        write_summary("qa_summary.json",
                      {"solver": f"QuantumAnnealing{cegar_tag} (forward)",
                       "qa": {"status": "skipped",
                              "reason": "no DWAVE_API_TOKEN found in ../.env"}})
    else:
        try:
            import networkx as nx
            from minorminer import find_embedding
            from dwave.system import DWaveSampler
            from dwave.embedding.chain_strength import uniform_torque_compensation

            print(f"\n[3/3] QA ({QA_RUNS} runs, forward {s['anneal_us']}us, "
                  f"reads={s['qa_reads']}, cs prefactor={s['cs']})...")
            base = DWaveSampler(token=token, solver=SOLVER_NAME)
            source = nx.Graph()
            source.add_nodes_from(bqm.variables)
            source.add_edges_from(bqm.quadratic.keys())
            t_emb = time.time()
            embedding = find_embedding(source, base.edgelist, tries=20,
                                       chainlength_patience=10,
                                       random_seed=EMBEDDING_SEED)
            emb_wall = time.time() - t_emb
            if not embedding or (set(bqm.variables) - set(embedding)):
                raise RuntimeError("no valid embedding found for this instance "
                                   "on the QPU (too large / too dense).")
            chain_lengths = [len(v) for v in embedding.values()]
            print(f"      Solver: {base.solver.name}; embedding (seed "
                  f"{EMBEDDING_SEED}): {sum(chain_lengths)} qubits, "
                  f"max_chain={max(chain_lengths)}")
            sample_kwargs = {
                "num_reads": int(s["qa_reads"]),
                "annealing_time": int(s["anneal_us"]),
                "chain_strength": partial(uniform_torque_compensation,
                                          prefactor=float(s["cs"]))}
            qa_runs, qa_sols = [], []
            for r in range(QA_RUNS):
                t0 = time.time()
                res = solve_run_penalty_resilient(
                    inst, encoding, A, B, M, allowed, base, embedding,
                    sample_kwargs, A, cycle_max_iter, EMBEDDING_SEED + r)
                wall = time.time() - t0
                rec, _ = _run_record(
                    r + 1, EMBEDDING_SEED + r, res["energy"], wall,
                    res["solution"], inst, qpu_us=res["qpu_us"],
                    cbf=(res["cbf_best"], res["cbf_mean"], res["cbf_max"]),
                    num_reads_eff=res["num_reads_effective"],
                    cycle_iters=res.get("cycle_iterations"))
                qa_runs.append(rec)
                qa_sols.append((res["energy"], rec["valid"], res["solution"],
                                res.get("sample")))
                print(f"      Run {r+1:2d}/{QA_RUNS}  E={res['energy']:.0f}  "
                      f"qpu={res['qpu_us']/1000:.0f}ms  "
                      f"cbf={res['cbf_max']*100:.1f}%  "
                      f"[{_viol_tag(rec)}]")
            qa_best_e, qa_best_valid, qa_best_sol, qa_best_sample = \
                _best_display(qa_sols)
            qa_agg = _aggregate(qa_runs)
            write_summary("qa_summary.json",
                          {"solver": f"QuantumAnnealing{cegar_tag} (forward)", "qa": {
                              "hyperparameters": {
                                  "num_runs": QA_RUNS,
                                  "num_reads": int(s["qa_reads"]),
                                  "annealing_time_us": int(s["anneal_us"]),
                                  "chain_strength_prefactor": float(s["cs"]),
                                  "solver_requested": SOLVER_NAME,
                                  "solver_used": base.solver.name,
                                  "embedding_seed": EMBEDDING_SEED},
                              "embedding": {
                                  "qubits": sum(chain_lengths),
                                  "chains": len(chain_lengths),
                                  "max_chain_length": max(chain_lengths),
                                  "find_embedding_wall_seconds": emb_wall},
                              "aggregate": {**qa_agg, "energy_gap_to_min": (
                                  qa_agg["best_energy"] - theo_min
                                  if theo_min is not None else None)},
                              "analysis": analyze_runs(
                                  qa_runs, theo_min if theo_min is not None
                                  else qa_agg["best_energy"]),
                              "per_run": qa_runs,
                              "best_solution": {f"{x},{y}": int(c)
                                                for (x, y), c in qa_best_sol.items()},
                          }})
            panels["QA"] = (qa_best_sol,
                            f"E = {qa_best_e:.0f} (min {theo_min})\n"
                            f"{qa_agg['valid_runs']}/{QA_RUNS} valid",
                            qa_best_sample)
        except Exception as e:
            print(f"\n[3/3] QA failed: {e}")
            panels["QA"] = (None, f"unavailable\n({str(e)[:40]})", None)
            write_summary("qa_summary.json",
                          {"solver": f"QuantumAnnealing{cegar_tag} (forward)",
                           "qa": {"status": "unavailable", "reason": str(e)}})

    # --------------------------------------------------- combined 3-panel plot
    fig, axes = plt.subplots(1, 3, figsize=(13, 5))
    for ax, name in zip(axes, ("SAT", "SA", "QA")):
        sol, subtitle, sample = panels[name]
        # Edge encoding: draw only the ACTIVE edges, so two same-coloured cells
        # without an edge between them stay visibly separate (same as in the
        # experiments, see experiments/cell_vs_edge_qa/run.py).
        draw_edges = (active_edges_for_plot(inst, sample, allowed)
                      if (encoding == "edge" and sample is not None) else None)
        _draw_on_ax(ax, inst, sol, f"{name}\n{subtitle}", edges=draw_edges)
    fig.suptitle(f"Flow-Free {size} instance '{args.instance}' - solved by "
                 f"SAT, SA and QA ({encoding} encoding)", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    plot_path = run_dir / f"demonstrator_{args.instance}_{encoding}.png"
    fig.savefig(str(plot_path), dpi=150, bbox_inches="tight")
    plt.close(fig)

    # --------------------------------------------------------------- console
    print("\n" + "=" * 64)
    print(f"  Result ({size}, {encoding}):  target E = {theo_min}")
    print(f"    SAT: {'valid' if sat_valid else 'INVALID'}")
    print(f"    SA : {sa_agg['valid_runs']}/{SA_RUNS} valid "
          f"(best E={sa_agg['best_energy']:.0f})")
    qtxt = panels['QA'][1].replace(chr(10), "  ")
    print(f"    QA : {qtxt}")
    print(f"  Summaries + plot written to: {run_dir}")
    print("=" * 64)


if __name__ == "__main__":
    main()
