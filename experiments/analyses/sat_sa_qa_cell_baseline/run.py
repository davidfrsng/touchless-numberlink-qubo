"""sat_sa_qa_cell_baseline - das ERSTE BA-Experiment: zeigt mit minimalem Code,
dass das Baseline-Modell (cell-Encoding) ueber ALLE drei Solver funktioniert.

Eine einzige Instanz (4x4) wird nacheinander geloest mit:
  1. SAT  - solve_sat (Glucose3 + CEGAR), exakt, deterministisch  -> 1 Lauf
  2. SA   - solve_run_cegar_sa (Simulated Annealing + CEGAR)       -> 3 Laeufe
  3. QA   - solve_run_penalty (Quantum Annealing + CEGAR, QPU)     -> 3 Laeufe

Alle drei nutzen DASSELBE cell-QUBO (gleiche Penalties aus penalty_tuning_cell,
gleicher Preprocessing-Filter), damit der Vergleich fair ist. Es werden nur die
vorhandenen Werkzeuge aus qa_solver/sa_solver/sat_solver wiederverwendet.

QA bewusst MINIMAL: forward Annealing 20us, num_reads=1000, Chain-Strength =
D-Wave-Standard (kein uniform_torque) - die einfachste QA-Variante.

Outputs (results/sat_sa_qa_cell_baseline/<timestamp>/):
  - summary.json   (ausfuehrlich: Instanz, QUBO, Filter, theo_min, pro Solver
                    Hyperparameter/per_run/aggregate/analyze_runs, Vergleich)
  - baseline_4x4.png  (1 Bild, 3 Panels: SAT | SA | QA)
"""
import sys
import os
import json
import time
import statistics
from datetime import datetime, date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC / "sa"))
sys.path.insert(0, str(SRC / "sat"))
sys.path.insert(0, str(SRC / "qa"))
sys.path.insert(0, str(SRC / "heuristics"))
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(ROOT / "experiments" / "analyses" / "solution_verifier"))

from dotenv import load_dotenv  # noqa: E402
load_dotenv(ROOT / ".env")

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import networkx as nx  # noqa: E402
from dwave.system import DWaveSampler  # noqa: E402
from minorminer import find_embedding  # noqa: E402

from sa_solver_easy import load_instance  # noqa: E402
from sat_solver import solve_sat  # noqa: E402
from cegar_sa import solve_run_cegar_sa  # noqa: E402
from sampling import solve_run_penalty  # noqa: E402
from qubo import (  # noqa: E402
    qubo_stats, build_bqm_fixed, theoretical_min_energy, reference_solution)
from solution_verifier import verify  # noqa: E402
from visualize import draw_instance  # noqa: E402
from analyze import analyze_runs  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter, filter_stats)
from benchmark_stats import categorize_violations  # noqa: E402
from experiment_utils import lib_version, latest_best_penalty  # noqa: E402
import qpu_budget  # noqa: E402

# Fixe Konfiguration (Baseline-Experiment, eine Instanz, minimaler Code).
INSTANCE = "data/4x4/normal/v1.py"
ENCODING = "cell"
SOLVER_NAME = "Advantage2_system1"
EMBEDDING_SEED = 42
SEED_BASE = 42
CYCLE_MAX_ITER = 5
# SA: minimal, loest 4x4 zuverlaessig.
SA_RUNS, SA_READS, SA_SWEEPS = 3, 1000, 1000
# QA: minimal (forward 20us, Chain-Strength D-Wave-Standard).
QA_RUNS, QA_READS, QA_ANNEAL_US = 3, 1000, 20


def _run_record(r, seed, energy, wall, solution, inst, qpu_us=0,
                cbf=(0.0, 0.0, 0.0), num_reads_eff=None, cycle_iters=None):
    """Per-Run-Dict im analyze_runs-Schema (cbf/qpu=0 fuer SAT/SA)."""
    viol = verify(inst, solution)
    cats = categorize_violations(viol)
    return {
        "run_index": r, "seed": seed, "energy": energy, "wall_seconds": wall,
        "qpu_access_us": qpu_us,
        "chain_break_fraction_best": cbf[0],
        "chain_break_fraction_mean": cbf[1],
        "chain_break_fraction_max": cbf[2],
        "num_reads_effective": num_reads_eff,
        "valid": len(viol) == 0, "n_violations": len(viol),
        "violation_categories": cats, "cycle_iterations": cycle_iters,
        "repaired_by_sat": False,
    }, viol


def _aggregate(runs, label):
    valid = sum(1 for r in runs if r["valid"])
    best = min(r["energy"] for r in runs)
    return {
        "best_energy": best,
        "mean_energy": statistics.mean(r["energy"] for r in runs),
        "valid_runs": valid, "total_runs": len(runs),
        "success_rate": valid / len(runs),
        "total_wall_seconds": sum(r["wall_seconds"] for r in runs),
        "total_qpu_us": sum(r["qpu_access_us"] for r in runs),
    }


def main():
    inst_arg = str(ROOT / INSTANCE)
    inst = load_instance(inst_arg)
    size = f"{inst.WIDTH}x{inst.HEIGHT}"

    # Penalty fuer SA UND QA identisch aus penalty_tuning_cell (kein Default).
    best_pen, pen_src = latest_best_penalty(ROOT, ENCODING)
    if best_pen is None:
        print("[X] Keine Penalty gefunden: penalty_tuning_cell-Lauf in results/ "
              "fehlt. Zuerst 'python experiments/analyses/penalty_tuning_cell/"
              "run.py' ausfuehren.")
        sys.exit(1)
    A, B, M = float(best_pen["A"]), float(best_pen["B"]), float(best_pen.get("M", 0.0))

    token = os.environ.get("DWAVE_API_TOKEN")
    if not token or token == "PUT_YOUR_TOKEN_HERE":
        print("[X] DWAVE_API_TOKEN nicht gefunden (fuer QA noetig).")
        sys.exit(1)

    RUN_DIR = (ROOT / "results" / "sat_sa_qa_cell_baseline" /
               datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    RUN_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Instanz:  {inst_arg} ({size}, {inst.NUM_COLORS} Farben)")
    print(f"Output:   {RUN_DIR}")
    print(f"Encoding: {ENCODING}")
    print(f"Penalty:  A={A:.0f} B={B:.0f} M={M:.0f} (Quelle: penalty_tuning_"
          f"{ENCODING} -> {Path(pen_src).parent.name})")

    # Preprocessing-Filter (identisch fuer alle drei Solver).
    allowed = endpoint_color_filter(inst)
    allowed = manhattan_distance_filter(inst, allowed)
    allowed = degree_consistency_filter(inst, allowed)
    fstats = filter_stats(inst, allowed)
    print(f"Filter:   {fstats['n_variables_before']} -> "
          f"{fstats['n_variables_after']} Vars")

    qstats = qubo_stats(inst, encoding=ENCODING, A=A, B=B, M=M, allowed=allowed)
    bqm = build_bqm_fixed(inst, encoding=ENCODING, A=A, B=B, M=M, allowed=allowed)
    print(f"QUBO:     {len(bqm.variables)} Variablen, "
          f"{len(bqm.quadratic)} quadratische Terme")

    ref_sol = reference_solution(inst)
    theo_min = (theoretical_min_energy(bqm, inst, ENCODING, ref_sol, allowed)
                if ref_sol is not None else None)
    print(f"Ziel-E:   {theo_min} (QUBO-Grundzustand)\n")

    # ---------------------------------------------------------------- 1. SAT
    print("[1/3] SAT (Glucose3 + CEGAR)...")
    t0 = time.time()
    sat_sol, sat_elapsed, sat_iters = solve_sat(inst)
    sat_wall = time.time() - t0
    sat_viol = verify(inst, sat_sol) if sat_sol else ["keine Loesung"]
    print(f"      {sat_iters} CEGAR-Iter, {sat_elapsed*1000:.1f}ms, "
          f"{'OK' if not sat_viol else 'X'}")

    # ----------------------------------------------------------------- 2. SA
    print(f"\n[2/3] SA ({SA_RUNS} Laeufe, {SA_READS}x{SA_SWEEPS})...")
    sa_runs, sa_best_e, sa_best_sol, sa_best_viol = [], float("inf"), None, []
    for r in range(SA_RUNS):
        seed = SEED_BASE + r
        t0 = time.time()
        res = solve_run_cegar_sa(inst, ENCODING, A, B, M, allowed,
                                 SA_READS, SA_SWEEPS, seed, A, CYCLE_MAX_ITER)
        wall = time.time() - t0
        rec, viol = _run_record(r + 1, seed, res["energy"], wall,
                                 res["solution"], inst,
                                 num_reads_eff=res.get("num_reads_effective"),
                                 cycle_iters=res.get("cycle_iterations"))
        sa_runs.append(rec)
        print(f"      Run {r+1}/{SA_RUNS}  E={res['energy']:.0f}  "
              f"wall={wall:.1f}s  [{'OK' if rec['valid'] else str(len(viol))+'V'}]")
        if res["energy"] < sa_best_e:
            sa_best_e, sa_best_sol, sa_best_viol = res["energy"], res["solution"], viol

    # ----------------------------------------------------------------- 3. QA
    print(f"\n[3/3] QA ({QA_RUNS} Laeufe, forward {QA_ANNEAL_US}us, "
          f"reads={QA_READS}, Chain-Strength D-Wave-Standard)...")
    base = DWaveSampler(token=token, solver=SOLVER_NAME)
    qpu_solver_name = base.solver.name
    topology = base.properties.get("topology", {}).get("type", "?")
    source = nx.Graph()
    source.add_nodes_from(bqm.variables)
    source.add_edges_from(bqm.quadratic.keys())
    t_emb = time.time()
    embedding = find_embedding(source, base.edgelist, tries=20,
                               chainlength_patience=10, random_seed=EMBEDDING_SEED)
    emb_wall = time.time() - t_emb
    if not embedding or (set(bqm.variables) - set(embedding)):
        print("[X] Kein gueltiges Embedding gefunden.")
        sys.exit(1)
    chain_lengths = [len(v) for v in embedding.values()]
    emb_qubits, emb_chains = sum(chain_lengths), len(chain_lengths)
    print(f"      Solver: {qpu_solver_name} ({topology}); Embedding: "
          f"{emb_qubits} Qubits, max_chain={max(chain_lengths)}")

    # MINIMAL: kein chain_strength -> D-Wave-Standard.
    sample_kwargs = {"num_reads": QA_READS, "annealing_time": QA_ANNEAL_US}
    qa_runs, qa_best_e, qa_best_sol, qa_best_viol = [], float("inf"), None, []
    for r in range(QA_RUNS):
        t0 = time.time()
        res = solve_run_penalty(inst, ENCODING, A, B, M, allowed, base, embedding,
                                sample_kwargs, A, CYCLE_MAX_ITER, EMBEDDING_SEED + r)
        wall = time.time() - t0
        rec, viol = _run_record(
            r + 1, EMBEDDING_SEED + r, res["energy"], wall, res["solution"], inst,
            qpu_us=res["qpu_us"],
            cbf=(res["cbf_best"], res["cbf_mean"], res["cbf_max"]),
            num_reads_eff=res["num_reads_effective"],
            cycle_iters=res.get("cycle_iterations"))
        qa_runs.append(rec)
        print(f"      Run {r+1}/{QA_RUNS}  E={res['energy']:.0f}  "
              f"qpu={res['qpu_us']/1000:.0f}ms  cbf={res['cbf_max']*100:.1f}%  "
              f"[{'OK' if rec['valid'] else str(len(viol))+'V'}]")
        if res["energy"] < qa_best_e:
            qa_best_e, qa_best_sol, qa_best_viol = res["energy"], res["solution"], viol
        qpu_budget.update(ROOT, res["qpu_us"], qpu_solver_name, RUN_DIR,
                          num_calls=res.get("cycle_iterations") or 1)

    # ----------------------------------------------------------- Kombi-Bild
    sat_valid = not sat_viol
    sa_valid = sum(1 for r in sa_runs if r["valid"])
    qa_valid = sum(1 for r in qa_runs if r["valid"])
    fig, axes = plt.subplots(1, 3, figsize=(inst.WIDTH * 3 + 2, inst.HEIGHT + 1))
    fig.patch.set_facecolor("#111111")
    panels = [
        (axes[0], sat_sol, "SAT (Glucose3)",
         f"{sat_iters} CEGAR-Iter, {sat_elapsed*1000:.0f}ms  "
         f"[{'OK' if sat_valid else 'X'}]"),
        (axes[1], sa_best_sol, "SA",
         f"best E={sa_best_e:.0f}  {sa_valid}/{SA_RUNS} OK"),
        (axes[2], qa_best_sol, "QA (forward)",
         f"best E={qa_best_e:.0f}  {qa_valid}/{QA_RUNS} OK"),
    ]
    for ax, sol, name, sub in panels:
        draw_instance(inst, solution=sol, title=f"{name}\n{sub}", ax=ax)
    fig.suptitle(f"Baseline {size} (cell)  -  SAT / SA / QA",
                 color="white", fontsize=15)
    plt.tight_layout()
    img = RUN_DIR / "baseline_4x4.png"
    plt.savefig(str(img), dpi=150, facecolor=fig.get_facecolor(),
                bbox_inches="tight")
    plt.close(fig)

    # --------------------------------------------------------------- Summary
    qubo_block = {
        "num_logical_variables": qstats["num_logical_variables"],
        "num_logical_variables_used": qstats.get("num_logical_variables_used"),
        "num_aux_variables": qstats["num_aux_variables"],
        "num_total_variables": qstats["num_total_variables"],
        "num_quadratic_terms": qstats["num_quadratic_terms"],
        "num_linear_terms": qstats["num_linear_terms"],
        "qubo_density": qstats["qubo_density"],
        "num_variables_after_fixing": len(bqm.variables),
        "num_quadratic_after_fixing": len(bqm.quadratic),
    }
    summary = {
        "metadata": {
            "experiment_name": "sat_sa_qa_cell_baseline",
            "description": "Baseline-Nachweis: dieselbe 4x4-Instanz mit SAT, SA "
                           "und QA (cell-Encoding) unter identischem QUBO/Filter.",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "encoding": ENCODING,
            "source_module": "experiments/analyses/sat_sa_qa_cell_baseline/run.py",
            "solvers": ["SAT (Glucose3+CEGAR)", "SimulatedAnnealing+CEGAR",
                        "QuantumAnnealing+CEGAR (forward)"],
            "libraries": {
                "dwave-system": lib_version("dwave-system"),
                "dwave-samplers": lib_version("dwave-samplers"),
            },
        },
        "instance": {
            "name": Path(inst_arg).stem, "source": inst_arg,
            "grid_width": inst.WIDTH, "grid_height": inst.HEIGHT,
            "num_colors": inst.NUM_COLORS,
            "num_cells": inst.WIDTH * inst.HEIGHT,
            "num_endpoints": qstats["num_endpoints"],
            "num_free_cells": qstats["num_free_cells"],
        },
        "penalties": {"A": A, "B": B, "M": M,
                      "source": f"penalty_tuning_{ENCODING} "
                                f"({Path(pen_src).parent.name})"},
        "qubo": qubo_block,
        "preprocessing": {
            "filter_used": True,
            "filter_type": "endpoint+manhattan+degree_consistency",
            "n_variables_before": fstats["n_variables_before"],
            "n_variables_after": fstats["n_variables_after"],
            "reduction_factor": fstats["reduction_factor"],
            "search_space_before": fstats["search_space_before"],
            "search_space_after": fstats["search_space_after"],
        },
        "theoretical_min_energy": theo_min,
        "cycle_handling": {"mode": "penalty (CEGAR)",
                           "cycle_max_iter": CYCLE_MAX_ITER, "cycle_penalty": A},
        "sat": {
            "solver": "Glucose3 (CEGAR)",
            "cegar_iterations": sat_iters,
            "solve_seconds": sat_elapsed,
            "wall_seconds": sat_wall,
            "valid": sat_valid,
            "n_violations": len(sat_viol) if not sat_valid else 0,
            "solution": ({f"{x},{y}": int(c) for (x, y), c in sat_sol.items()}
                         if sat_sol else None),
        },
        "sa": {
            "hyperparameters": {"num_runs": SA_RUNS, "num_reads": SA_READS,
                                "num_sweeps": SA_SWEEPS, "seed_base": SEED_BASE},
            "aggregate": _aggregate(sa_runs, "SA"),
            "analysis": analyze_runs(sa_runs, sa_best_e),
            "per_run": sa_runs,
            "best_solution": {f"{x},{y}": int(c)
                              for (x, y), c in sa_best_sol.items()},
            "best_violations": sa_best_viol,
        },
        "qa": {
            "hyperparameters": {
                "num_runs": QA_RUNS, "num_reads": QA_READS,
                "anneal_mode": "standard (forward)",
                "annealing_time_us": QA_ANNEAL_US,
                "chain_strength": "D-Wave-Standard (kein uniform_torque)",
                "solver_requested": SOLVER_NAME, "solver_used": qpu_solver_name,
                "qpu_topology": topology, "embedding_seed": EMBEDDING_SEED,
            },
            "embedding": {
                "qubits": emb_qubits, "chains": emb_chains,
                "max_chain_length": max(chain_lengths),
                "mean_chain_length": emb_qubits / emb_chains,
                "find_embedding_wall_seconds": emb_wall,
            },
            "aggregate": {**_aggregate(qa_runs, "QA"),
                          "energy_gap_to_min": (qa_best_e - theo_min
                                                if theo_min is not None else None)},
            "analysis": analyze_runs(qa_runs, qa_best_e),
            "per_run": qa_runs,
            "best_solution": {f"{x},{y}": int(c)
                              for (x, y), c in qa_best_sol.items()},
            "best_violations": qa_best_viol,
        },
        "comparison": {
            "theoretical_min_energy": theo_min,
            "sat_valid": sat_valid,
            "sa_success_rate": sa_valid / SA_RUNS,
            "qa_success_rate": qa_valid / QA_RUNS,
            "sa_best_energy": sa_best_e,
            "qa_best_energy": qa_best_e,
            "all_solvers_valid": bool(sat_valid and sa_valid and qa_valid),
        },
        "image": img.name,
    }
    (RUN_DIR / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")

    print(f"\n=== Baseline {size} ===")
    print(f"  SAT: {'OK' if sat_valid else 'X'}  | "
          f"SA: {sa_valid}/{SA_RUNS} (best E={sa_best_e:.0f})  | "
          f"QA: {qa_valid}/{QA_RUNS} (best E={qa_best_e:.0f})  | "
          f"Ziel-E={theo_min}")
    print(f"  {qpu_budget.format_summary(qpu_budget.load(ROOT))}")
    print(f"\nBild:    {img}")
    print(f"Summary: {RUN_DIR / 'summary.json'}")


if __name__ == "__main__":
    main()
