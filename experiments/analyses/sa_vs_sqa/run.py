"""sa_vs_sqa - SA vs Simulated Quantum Annealing (Pfadintegral-QMC) auf identischem QUBO.

QPU-FREIER Mechanismus-Test (beide Solver klassisch, CPU): vergleicht pro Instanz
Simulated Annealing (thermisches Hopping) gegen Simulated Quantum Annealing (SQA,
simuliert Quanten-Tunneln via Pfadintegral-QMC / Trotter-Replikas) auf demselben
QUBO, denselben Penalties, demselben Preprocessing-Filter und demselben CEGAR.

  sa   - dwave.samplers.SimulatedAnnealingSampler + CEGAR
  sqa  - dwave.samplers.PathIntegralAnnealingSampler (Transversalfeld-Schedule
         Gamma0 hoch->0) + CEGAR

Beide mit IDENTISCHEN, UNGETUNTEN Baseline-Parametern (num_reads x num_sweeps wie
im sat_sa_qa_cell_baseline-Experiment) -> gematchtes Compute-Budget. Damit ist
der einzige Unterschied das Transversalfeld (Tunneln vs thermisch). Penalties
(A/B/M) kommen aus penalty_tuning_<enc> (gleiches QUBO -> Energien vergleichbar).

Erwartung (Doku Session 15): auf Flow-Free SQA ~ SA (breite, flache Barrieren ->
Tunneln bringt nichts). Zur Absicherung laeuft eine WEAK-STRONG-CLUSTER-Positiv-
kontrolle mit (hohe, schmale Barriere), wo SQA >> SA bekannt ist - das belegt,
dass der SQA-Sampler Tunneln wirklich abbildet.

Encoding: EIN Lauf = EIN Encoding (--qubo=cell ODER edge, Default edge).

Instanz-Auswahl (Default): max_chain-Spread (n=25) aus instance_audit_<enc>, wie
sa_vs_qa - fuer direkte Vergleichbarkeit. (0 QPU: max_chain ist hier nur ein
Haerte-Proxy / die x-Achse, kein Embedding noetig.)

Aufruf:
  python run.py [instance ...] [--qubo=cell|edge] [--no-filter] [--num_runs=N]
                [--max_instances=N] [--num_reads=N] [--num_sweeps=N]
                [--Gamma0=2.0] [--no-wsc]
                [--A=.. --B=.. --M=..]          (gelten fuer BEIDE Solver)
                [--no-analyze] [--no-visualize]

Outputs (results/sa_vs_sqa/<timestamp>/):
  - summary.json     (volles Metrik-Set je Instanz x {sa, sqa} + WSC-Kontrolle)
  - analysis.json    (analyze_runs je Instanz/Solver)
  - comparison.json  (sa-vs-sqa-Auswertung; src/sa_vs_sqa/analyze.py)
  - *.png            (Vergleichsplots; src/sa_vs_sqa/visualize.py)
"""
import sys
import os
import json
import glob
import time
import statistics
from datetime import datetime, date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC / "sa"))
sys.path.insert(0, str(SRC / "sat"))
sys.path.insert(0, str(SRC / "sqa"))
sys.path.insert(0, str(SRC / "qa"))
sys.path.insert(0, str(SRC / "heuristics"))
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(ROOT / "experiments" / "analyses" / "solution_verifier"))

import subprocess  # noqa: E402

from sa_solver_easy import load_instance  # noqa: E402
from qubo import (  # noqa: E402
    qubo_stats, build_bqm_fixed, theoretical_min_energy, reference_solution,
    ENCODINGS, DEFAULT_ENCODING)
from solution_verifier import verify  # noqa: E402
from visualize import draw_instance  # noqa: E402
from analyze import analyze_runs  # noqa: E402
from benchmark_stats import categorize_violations, tts_99  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter, filter_stats)
from cegar_sa import solve_run_cegar_sa  # noqa: E402
from cegar_sqa import solve_run_cegar_sqa, build_sqa_schedule, DEFAULT_GAMMA0  # noqa: E402
from experiment_utils import (  # noqa: E402
    parse_cli, lib_version, resolve_instance_arg, latest_best_penalty)
from sa_vs_sqa.wsc import weak_strong_cluster_bqm  # noqa: E402
from dwave.samplers import (  # noqa: E402
    SimulatedAnnealingSampler, PathIntegralAnnealingSampler)

GS_EPS = 0.5
SEED_BASE = 42
# Ungetunte Baseline-Parameter (exakt wie sat_sa_qa_cell_baseline), gematcht
# zwischen SA und SQA -> gematchtes Compute-Budget.
BASE_READS, BASE_SWEEPS, CYCLE_MAX_ITER = 1000, 1000, 5
SA_VS_SQA_NUM_INSTANCES = 25

# Weak-Strong-Cluster-Positivkontrolle (hohe, schmale Barriere -> SQA >> SA).
WSC_BLOCK_SIZE, WSC_N_PAIRS = 16, 4

# Encoding-UNABHAENGIGE SAT-Achse (Fallback, falls noch kein Audit existiert).
SAT_HARDNESS_JSON = ROOT / "results" / "cell_vs_edge_qa" / "instance_hardness.json"


# ----------------------------------------------------------------------------
# Instanz-Satz + Penalties (0 QPU)
# ----------------------------------------------------------------------------
def load_hardness(encoding):
    """{name: path} + haertesortierte Namensliste + Audit-Zeilen (mit max_chain)
    aus dem neuesten instance_audit_<enc>-Lauf. Fallback: SAT-Effort (rows=None).
    Gibt (name_to_path, sorted_names, rows, source)."""
    pattern = str(ROOT / "results" / f"instance_audit_{encoding}" / "*" /
                  "audit.json")
    cands = sorted(glob.glob(pattern))
    if cands:
        d = json.loads(Path(cands[-1]).read_text(encoding="utf-8"))
        return (dict(d["name_to_path"]), list(d["instances_sorted_by_hardness"]),
                list(d.get("instances", [])),
                f"instance_audit_{encoding} ({Path(cands[-1]).parent.name})")
    if SAT_HARDNESS_JSON.exists():
        d = json.loads(SAT_HARDNESS_JSON.read_text(encoding="utf-8"))
        name_path = {e["name"]: e["path"] for e in d["instances"]}
        order = [e["name"] for e in sorted(
            d["instances"], key=lambda e: e.get("hardness_rank", 1e9))
            if e.get("sat_solvable") and e.get("category") == "normal"]
        print(f"[!] kein instance_audit_{encoding} -> Fallback SAT-Haerte "
              f"(KEIN max_chain-Spread).")
        return name_path, order, None, "SAT-Effort (Fallback, kein max_chain)"
    return {}, [], None, "keine"


def select_instances(audit_rows, n):
    """Gleichmaessiger Spread ueber das max_chain-Spektrum: nur loesbare,
    embeddbare Instanzen (max_chain vorhanden), aufsteigend, dann n Stuetzstellen
    inkl. beider Enden. (0 QPU: max_chain ist hier Haerte-Proxy/x-Achse.)"""
    cand = [r for r in audit_rows
            if r.get("sat_solvable") and r.get("max_chain") is not None]
    cand.sort(key=lambda r: (r["max_chain"], r.get("seed_residual") or 0.0,
                             r["instance"]))
    if n <= 1:
        return cand[:1]
    if len(cand) > n:
        idx = sorted({round(i * (len(cand) - 1) / (n - 1)) for i in range(n)})
        j = 0
        while len(idx) < n and j < len(cand):
            if j not in idx:
                idx.append(j)
            j += 1
        cand = [cand[i] for i in sorted(idx)[:n]]
    return cand


# ----------------------------------------------------------------------------
# Aggregation (geteilt zwischen SA-, SQA- und WSC-Block)
# ----------------------------------------------------------------------------
def approximation_ratio(energy, theo_min):
    if theo_min is None or theo_min == 0:
        return None
    return energy / theo_min


def aggregate_runs(runs, reads_gs, reads_tot, e_weighted, best_energy,
                   theo_min, num_runs):
    """aggregate-Block im cell_vs_edge_qa-Schema. Beide Solver sind CPU ->
    qpu_access_us=0, chain_break=0 in jedem per_run."""
    valid_runs = sum(1 for r in runs if r["valid"])
    success_rate = valid_runs / num_runs
    mean_wall_s = statistics.mean(r["wall_seconds"] for r in runs)
    p_gs_read = reads_gs / reads_tot if reads_tot else None
    resid = ((e_weighted / reads_tot - theo_min) / abs(theo_min)
             if (reads_tot and theo_min not in (None, 0)) else None)
    analysis = analyze_runs(runs, best_energy)
    aggregate = {
        "best_energy": best_energy,
        "mean_energy": statistics.mean(r["energy"] for r in runs),
        "theoretical_min_energy": theo_min,
        "energy_gap_to_min": (best_energy - theo_min
                              if theo_min is not None else None),
        "approximation_ratio_best": approximation_ratio(best_energy, theo_min),
        "valid_runs": valid_runs,
        "total_runs": num_runs,
        "success_rate": success_rate,
        "success_rate_ci95_wilson": analysis["success"]["success_rate_ci95_wilson"],
        "ground_state_probability_run_level":
            analysis["energy"]["ground_state_probability"],
        "ground_state_probability_read_level": p_gs_read,
        "residual_energy_normalized": resid,
        "tts_99_to_solution_wall_seconds": tts_99(mean_wall_s, success_rate),
        "mean_wall_seconds": mean_wall_s,
    }
    return aggregate, analysis, valid_runs


def _pack(aggregate, analysis, runs, best_solution, best_violations,
          best_energy, valid_runs):
    return {
        "aggregate": aggregate, "per_run": runs, "analysis": analysis,
        "best_solution": ({f"{x},{y}": int(c)
                           for (x, y), c in best_solution.items()}
                          if best_solution else None),
        "best_violations": best_violations,
        "_best_solution_obj": best_solution,
        "_best_energy": best_energy,
        "_valid_runs": valid_runs,
    }


# ----------------------------------------------------------------------------
# Solver-Block auf einer Flow-Free-Instanz (SA oder SQA, gleiche CEGAR-Logik)
# ----------------------------------------------------------------------------
def run_flowfree(solve_fn, inst, encoding, allowed, theo_min, num_runs, label):
    """num_runs CEGAR-Laeufe (solve_fn(seed) -> res-Dict) -> Metrik-Block."""
    runs = []
    reads_gs = reads_tot = 0
    e_weighted = 0.0
    best_energy = float("inf")
    best_solution, best_violations = None, []
    for r in range(num_runs):
        t0 = time.time()
        res = solve_fn(SEED_BASE + r)
        wall = time.time() - t0
        sol = res["solution"]
        viol = verify(inst, sol)
        cats = categorize_violations(viol)
        valid = len(viol) == 0
        runs.append({
            "run_index": r + 1,
            "energy": res["energy"],
            "wall_seconds": wall,
            "qpu_access_us": 0.0,
            "chain_break_fraction_best": 0.0,
            "chain_break_fraction_mean": 0.0,
            "chain_break_fraction_max": 0.0,
            "num_reads_effective": res["num_reads_effective"],
            "valid": valid,
            "n_violations": len(viol),
            "violation_categories": cats,
            "cycle_iterations": res.get("cycle_iterations"),
            "approximation_ratio": approximation_ratio(res["energy"], theo_min),
        })
        fe, fo = res.get("first_iter_energies"), res.get("first_iter_occurrences")
        if fe and theo_min is not None:
            reads_tot += sum(fo)
            reads_gs += sum(n for e, n in zip(fe, fo) if e <= theo_min + GS_EPS)
            e_weighted += sum(e * n for e, n in zip(fe, fo))
        if res["energy"] < best_energy:
            best_energy = res["energy"]
            best_solution, best_violations = sol, viol
        mark = "OK" if valid else (f"{len(viol)}V[cov={cats['coverage']} "
                                   f"ep={cats['endpoint']} deg={cats['degree']} "
                                   f"cyc={cats['cycle']}]")
        print(f"      [{label}] Run {r+1:>2}/{num_runs} E={res['energy']:>8.0f} "
              f"wall={wall*1000:>7.0f}ms cyc_it={res.get('cycle_iterations')}  "
              f"[{mark}]")
    aggregate, analysis, valid_runs = aggregate_runs(
        runs, reads_gs, reads_tot, e_weighted, best_energy, theo_min, num_runs)
    return _pack(aggregate, analysis, runs, best_solution, best_violations,
                 best_energy, valid_runs)


# ----------------------------------------------------------------------------
# Weak-Strong-Cluster-Positivkontrolle (kein Flow-Free, kein CEGAR/verify)
# ----------------------------------------------------------------------------
def run_wsc_solver(sample_fn, gs_energy, num_runs, label):
    """num_runs Sampler-Laeufe auf der WSC-Instanz. 'valid' = bester Read trifft
    den (bekannten) Grundzustand. Read-Verteilung -> read-level p_gs zum GS."""
    runs = []
    reads_gs = reads_tot = 0
    e_weighted = 0.0
    best_energy = float("inf")
    for r in range(num_runs):
        t0 = time.time()
        ss = sample_fn(SEED_BASE + r)
        wall = time.time() - t0
        rec = ss.record
        energies = [float(e) for e in rec.energy]
        occ = [int(n) for n in rec.num_occurrences]
        run_best = min(energies)
        valid = run_best <= gs_energy + GS_EPS
        runs.append({
            "run_index": r + 1, "energy": run_best, "wall_seconds": wall,
            "qpu_access_us": 0.0, "chain_break_fraction_best": 0.0,
            "chain_break_fraction_mean": 0.0, "chain_break_fraction_max": 0.0,
            "num_reads_effective": len(rec), "valid": valid,
            "n_violations": 0 if valid else 1, "violation_categories": {},
            "cycle_iterations": None,
            "approximation_ratio": approximation_ratio(run_best, gs_energy),
        })
        reads_tot += sum(occ)
        reads_gs += sum(n for e, n in zip(energies, occ) if e <= gs_energy + GS_EPS)
        e_weighted += sum(e * n for e, n in zip(energies, occ))
        best_energy = min(best_energy, run_best)
        print(f"      [{label}] Run {r+1:>2}/{num_runs} bestE={run_best:>9.1f} "
              f"wall={wall*1000:>7.0f}ms  [{'OK' if valid else 'miss'}]")
    aggregate, analysis, valid_runs = aggregate_runs(
        runs, reads_gs, reads_tot, e_weighted, best_energy, gs_energy, num_runs)
    return _pack(aggregate, analysis, runs, None, [], best_energy, valid_runs)


def prep_instance(inst, encoding, A, B, M, use_filter):
    """Filter -> allowed, bqm, qstats, theo_min."""
    allowed = fstats = None
    if use_filter:
        allowed = endpoint_color_filter(inst)
        allowed = manhattan_distance_filter(inst, allowed)
        allowed = degree_consistency_filter(inst, allowed)
        fstats = filter_stats(inst, allowed)
    qstats = qubo_stats(inst, encoding=encoding, A=A, B=B, M=M, allowed=allowed)
    bqm = build_bqm_fixed(inst, encoding=encoding, A=A, B=B, M=M, allowed=allowed)
    ref_sol = reference_solution(inst)
    theo_min = None
    if ref_sol is not None:
        try:
            theo_min = theoretical_min_energy(bqm, inst, encoding, ref_sol, allowed)
        except Exception as e:
            print(f"    [!] theo_min nicht berechenbar ({e})")
    return allowed, fstats, qstats, bqm, theo_min


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def main():
    use_filter, overrides, positional = parse_cli(sys.argv[1:])
    num_runs = int(overrides.pop("num_runs", 5))
    max_instances = overrides.pop("max_instances", None)
    encoding = overrides.pop("qubo", DEFAULT_ENCODING)
    num_reads = int(overrides.pop("num_reads", BASE_READS))
    num_sweeps = int(overrides.pop("num_sweeps", BASE_SWEEPS))
    Gamma0 = float(overrides.pop("Gamma0", DEFAULT_GAMMA0))
    if encoding not in ENCODINGS:
        print(f"[X] --qubo={encoding} unbekannt (erlaubt: {ENCODINGS})")
        sys.exit(1)
    do_analyze = "--no-analyze" not in positional
    do_visualize = "--no-visualize" not in positional
    do_wsc = "--no-wsc" not in positional
    positional = [p for p in positional if not p.startswith("--")]
    pen_over = {k: float(overrides[k]) for k in ("A", "B", "M") if k in overrides}

    name_path, hardness_order, audit_rows, hardness_source = load_hardness(encoding)
    n = int(max_instances) if max_instances is not None else SA_VS_SQA_NUM_INSTANCES
    if positional:
        instances = []
        for p in positional:
            if p in name_path:
                instances.append((p, name_path[p]))
            else:
                rp = resolve_instance_arg(p, {}, ROOT)
                instances.append((Path(rp).stem, rp))
    elif audit_rows is not None:
        cand = select_instances(audit_rows, n)
        instances = [(r["instance"], r["path"]) for r in cand]
        if cand:
            hardness_source += (f" -> max_chain-Spread "
                                f"[{cand[0]['max_chain']}..{cand[-1]['max_chain']}]")
    else:
        instances = [(nm, name_path[nm]) for nm in hardness_order
                     if nm in name_path][:n]
    if not instances:
        print("[X] keine Instanzen (Haerte-Ranking fehlt? Instanzen angeben).")
        sys.exit(1)

    # Penalties: identisch fuer SA und SQA (gleiches QUBO), aus penalty_tuning_<enc>.
    best, pen_src = latest_best_penalty(ROOT, encoding)
    if best is None and not pen_over:
        print(f"[X] keine Penalty (weder penalty_tuning_{encoding} noch --A/--B/--M). "
              f"Zuerst penalty_tuning_{encoding}/run.py.")
        sys.exit(1)
    A = pen_over.get("A", float(best["A"]) if best else 0.0)
    B = pen_over.get("B", float(best["B"]) if best else 0.0)
    M = pen_over.get("M", float(best.get("M", 0.0)) if best else 0.0)
    pen_source = (f"penalty_tuning_{encoding} ({Path(pen_src).parent.name})"
                  if best else "CLI") + (" (+CLI)" if pen_over and best else "")

    run_dir = (ROOT / "results" / "sa_vs_sqa" /
               datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    run_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 72)
    print("sa_vs_sqa - SA (thermisch) vs SQA (Tunneln) auf identischem QUBO  [0 QPU]")
    print("=" * 72)
    print(f"Output:    {run_dir}")
    print(f"Encoding:  {encoding}")
    print(f"Instanzen: {len(instances)} ({hardness_source}): "
          f"{[nm for nm, _ in instances]}")
    print(f"Runs:      {num_runs}/Instanz/Solver, Filter={use_filter}")
    print(f"Penalties: A={A:.0f} B={B:.0f} M={M:.0f} (beide Solver)  <- {pen_source}")
    print(f"Baseline:  {num_reads} reads x {num_sweeps} sweeps (ungetunt, gematcht), "
          f"cycle_max_iter={CYCLE_MAX_ITER}")
    print(f"SQA:       Gamma0={Gamma0} (Transversalfeld hoch->0)")
    print(f"WSC-Kontrolle: {'an' if do_wsc else 'aus'} "
          f"(block_size={WSC_BLOCK_SIZE}, n_pairs={WSC_N_PAIRS})")

    meta_cfg = {"A": A, "B": B, "M": M, "pen_source": pen_source,
                "num_reads": num_reads, "num_sweeps": num_sweeps,
                "Gamma0": Gamma0, "hardness_source": hardness_source,
                "do_wsc": do_wsc}

    results = {}
    draws = []
    for rank, (name, rel) in enumerate(instances):
        path = str(ROOT / rel) if not Path(rel).is_absolute() else rel
        inst = load_instance(path)
        size = f"{inst.WIDTH}x{inst.HEIGHT}"
        print(f"\n[{rank+1}/{len(instances)}] {name} ({size}, "
              f"{inst.NUM_COLORS} Farben)")
        allowed, fstats, qstats, bqm, theo_min = prep_instance(
            inst, encoding, A, B, M, use_filter)
        if theo_min is None:
            print("    [!] keine SAT-Referenz (theo_min/approx = n/a)")

        # encoding-spezifische max_chain (nur als Haerte-Achse, aus dem Audit)
        mc = next((r.get("max_chain") for r in (audit_rows or [])
                   if r.get("instance") == name), None)

        qubo_block = {
            "num_total_variables": qstats["num_total_variables"],
            "num_aux_variables": qstats["num_aux_variables"],
            "num_quadratic_terms": qstats["num_quadratic_terms"],
            "qubo_density": qstats["qubo_density"],
            "num_variables_after_fixing": len(bqm.variables),
            "num_quadratic_after_fixing": len(bqm.quadratic),
        }
        prep_block = {
            "filter_used": use_filter,
            "n_variables_before": fstats["n_variables_before"] if fstats else None,
            "n_variables_after": fstats["n_variables_after"] if fstats else None,
            "reduction_factor": fstats["reduction_factor"] if fstats else 1.0,
        }
        common = {"penalties": {"A": A, "B": B, "M": M}, "qubo": qubo_block,
                  "preprocessing": prep_block, "max_chain": mc}
        per_inst = {"instance": {
            "name": name, "grid_width": inst.WIDTH, "grid_height": inst.HEIGHT,
            "num_colors": inst.NUM_COLORS, "num_cells": inst.WIDTH * inst.HEIGHT,
            "hardness_rank": rank, "source": rel, "max_chain": mc,
            "is_control": False, "sat_reference_found": theo_min is not None}}

        print("  --- sa (thermisch) ---")
        sa = run_flowfree(
            lambda seed: solve_run_cegar_sa(inst, encoding, A, B, M, allowed,
                                            num_reads, num_sweeps, seed, A,
                                            CYCLE_MAX_ITER),
            inst, encoding, allowed, theo_min, num_runs, "sa")
        print("  --- sqa (Tunneln) ---")
        sqa = run_flowfree(
            lambda seed: solve_run_cegar_sqa(inst, encoding, A, B, M, allowed,
                                             num_reads, num_sweeps, seed, A,
                                             CYCLE_MAX_ITER, Gamma0),
            inst, encoding, allowed, theo_min, num_runs, "sqa")

        for solver, blk in (("sa", sa), ("sqa", sqa)):
            per_inst[solver] = {
                **common, "solver": solver, "embedding_failed": False,
                "config": {"num_reads": num_reads, "num_sweeps": num_sweeps,
                           "cycle_max_iter": CYCLE_MAX_ITER,
                           **({"Gamma0": Gamma0} if solver == "sqa" else {})},
                **{k: blk[k] for k in ("aggregate", "per_run", "analysis",
                                       "best_solution", "best_violations")}}
            if blk["_best_solution_obj"] is not None:
                draws.append((name, solver, inst, blk["_best_solution_obj"],
                              blk["_best_energy"], blk["_valid_runs"], num_runs))
        results[name] = per_inst
        write_summary(run_dir, encoding, meta_cfg, num_runs, use_filter, results)

    # --- Weak-Strong-Cluster-Positivkontrolle ---
    if do_wsc:
        print(f"\n[WSC] Positivkontrolle (block_size={WSC_BLOCK_SIZE}, "
              f"n_pairs={WSC_N_PAIRS}) - erwartet SQA >> SA")
        wbqm, _, ge, wmeta = weak_strong_cluster_bqm(
            block_size=WSC_BLOCK_SIZE, n_pairs=WSC_N_PAIRS)
        print(f"      Grundzustands-Energie = {ge:.1f}, "
              f"{wmeta['num_spins']} Spins")
        print("  --- sa ---")
        w_sa = run_wsc_solver(
            lambda seed: SimulatedAnnealingSampler().sample(
                wbqm, num_reads=num_reads, num_sweeps=num_sweeps, seed=seed),
            ge, num_runs, "sa")
        print("  --- sqa ---")
        br, Hd = build_sqa_schedule(wbqm, num_sweeps, Gamma0)
        w_sqa = run_wsc_solver(
            lambda seed: PathIntegralAnnealingSampler().sample(
                wbqm, num_reads=num_reads, num_sweeps=num_sweeps,
                num_sweeps_per_beta=1, beta_schedule_type="geometric",
                beta_range=br, Hd_field=Hd, seed=seed),
            ge, num_runs, "sqa")
        ctl = {"instance": {"name": "WSC_control", "is_control": True,
                            "ground_state_energy": ge, **wmeta,
                            "hardness_rank": len(instances)}}
        for solver, blk in (("sa", w_sa), ("sqa", w_sqa)):
            ctl[solver] = {"solver": solver, "embedding_failed": False,
                           "is_control": True, "max_chain": None,
                           "config": {"num_reads": num_reads,
                                      "num_sweeps": num_sweeps,
                                      **({"Gamma0": Gamma0} if solver == "sqa"
                                         else {})},
                           **{k: blk[k] for k in ("aggregate", "per_run",
                                                  "analysis")}}
        results["WSC_control"] = ctl
        print(f"      => SA p_gs={w_sa['aggregate']['ground_state_probability_read_level']:.3f} "
              f"vs SQA p_gs={w_sqa['aggregate']['ground_state_probability_read_level']:.3f}")

    write_summary(run_dir, encoding, meta_cfg, num_runs, use_filter, results)
    write_analysis(run_dir, results)

    for name, label, inst, sol, e, valid, total in draws:
        try:
            draw_instance(inst=inst, solution=sol, show=False,
                          out_path=str(run_dir / f"sol_{name}_{label}.png"),
                          title=f"{name} / {label}  E={e:.0f} ({valid}/{total} OK)")
        except Exception as ex:
            print(f"  [!] Zeichnen {name}/{label}: {ex}")

    print(f"\nSummary:  {run_dir / 'summary.json'}")
    if do_analyze:
        _run_script(SRC / "sa_vs_sqa" / "analyze.py", run_dir)
    if do_visualize:
        _run_script(SRC / "sa_vs_sqa" / "visualize.py", run_dir)


def _run_script(script, run_dir):
    try:
        subprocess.run([sys.executable, "-u", str(script), str(run_dir)],
                       check=False)
    except Exception as e:
        print(f"  [!] {script.name} fehlgeschlagen: {e}")


def write_summary(run_dir, encoding, meta_cfg, num_runs, use_filter, results):
    summary = {
        "metadata": {
            "experiment_name": "sa_vs_sqa",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "encoding": encoding,
            "solvers": ["sa", "sqa"],
            "solver_description": {
                "sa": "Simulated Annealing (thermisches Hopping, CPU) + CEGAR",
                "sqa": "Simulated Quantum Annealing (Pfadintegral-QMC, simuliert "
                       "Tunneln, CPU) + CEGAR",
            },
            "library": "dwave-samplers",
            "library_version": lib_version("dwave-samplers"),
            "source_module": "experiments/analyses/sa_vs_sqa/run.py",
            "cycle_handling": "CEGAR (add_cycle_penalty), beide auf CPU",
            "hardness_source": meta_cfg["hardness_source"],
            "fairness_note":
                "Identische Penalties + Filter + CEGAR + ungetunte Baseline-"
                "Parameter (reads x sweeps gematcht) -> gleiches QUBO und "
                "gematchtes Compute-Budget. Einziger Unterschied: das "
                "Transversalfeld (SQA simuliert Tunneln). Mechanismus-Test, 0 QPU.",
            "wsc_control_note":
                "Weak-Strong-Cluster-Positivkontrolle (hohe schmale Barriere): "
                "SQA >> SA erwartet -> belegt, dass der SQA-Sampler Tunneln "
                "abbildet und das Flow-Free-Negativergebnis aussagekraeftig ist.",
        },
        "config": {
            "num_runs": num_runs,
            "filter_used": use_filter,
            "penalties": {"A": meta_cfg["A"], "B": meta_cfg["B"], "M": meta_cfg["M"]},
            "penalty_source": meta_cfg["pen_source"],
            "num_reads": meta_cfg["num_reads"],
            "num_sweeps": meta_cfg["num_sweeps"],
            "cycle_max_iter": CYCLE_MAX_ITER,
            "Gamma0": meta_cfg["Gamma0"],
            "seed_base": SEED_BASE,
            "wsc_control": meta_cfg["do_wsc"],
        },
        "instances_sorted_by_hardness": [k for k in results if k != "WSC_control"],
        "results": results,
    }
    (run_dir / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")


def write_analysis(run_dir, results):
    analysis = {}
    for name, per in results.items():
        analysis[name] = {}
        for s in ("sa", "sqa"):
            blk = per.get(s, {})
            if blk and not blk.get("embedding_failed"):
                analysis[name][s] = blk.get("analysis")
    (run_dir / "analysis.json").write_text(
        json.dumps(analysis, indent=2), encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[Abbruch] Teil-Ergebnisse stehen in summary.json.")
        sys.exit(130)
