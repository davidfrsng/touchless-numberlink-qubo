"""phase_transitioning_sa - Phase-Transition-Studie: optimale Terminal-Paar-Zahl.

Forschungsfrage [RQ3 Phase Transition]:
  Wie viele Terminal-Paare (= Farben, 2 Endpunkte je Farbe) bei FESTER
  Gittergroesse liefern die beste Performance (kleinste TTS_99)?

Pro Gittergroesse wird die Farbzahl variiert und der KLASSISCHE Simulated-
Annealing-Solver (KEIN QPU, kein Embedding) mit den GETUNTEN Parametern auf jede
Instanz angesetzt. Gemessen wird das volle Benchmark-Metrik-Set; die zentrale
Groesse ist TTS_99 (wall-basiert, da SA klassisch). Das zeichnet die
Phasenuebergangs-Kurve TTS vs. Terminal-Paare je Gittergroesse.

Instanz-Satz (17 Instanzen, NUR 6x6, variierende Farbzahl, SAT-loesbar):
  6x6: 1x 3 Farben | 4x 4 Farben | 4x 5 Farben | 4x 6 Farben | 4x 7 Farben

Parameter:
  - SA getunt aus sa_tuning_<enc> (num_reads x num_sweeps), Penalties aus
    penalty_tuning_<enc> (cell 2/1/4, edge 1/1/0). CEGAR fuer Zyklen.
  - BEIDE Encodings in EINEM Lauf (cell UND edge), getrennt ausgewertet
    (--qubo=cell|edge|both, Default both). 0 QPU.

Aufruf:
  python run.py [--qubo=cell|edge|both] [--no-filter] [--num_runs=N]
                [--num_reads=N] [--num_sweeps=N]
                [--A=.. --B=.. --M=..]   (Penalty-Override, beide Encodings)
                [--resume=<run_dir>] [--no-analyze] [--no-visualize]

Outputs (results/phase_transitioning_sa/<timestamp>/):
  - summary.json     (volles Metrik-Set je (Encoding, Instanz))
  - analysis.json    (analyze_runs je (Encoding, Instanz))
  - phase_transition.json  (RQ3-Auswertung: optimale Farbzahl je Groesse)
  - *.png            (Phasenuebergangs-Plots; src/phase_transitioning_sa/visualize.py)
"""
import sys
import os
import json
import glob
import time
import statistics
import subprocess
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

from sa_solver_easy import load_instance  # noqa: E402
from qubo import (  # noqa: E402
    qubo_stats, build_bqm_fixed, theoretical_min_energy, reference_solution,
    ENCODINGS)
from solution_verifier import verify  # noqa: E402
from sat_solver import solve_sat  # noqa: E402
from analyze import analyze_runs  # noqa: E402
from benchmark_stats import categorize_violations, tts_99  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter, filter_stats)
from cegar_sa import solve_run_cegar_sa  # noqa: E402
from experiment_utils import (  # noqa: E402
    parse_cli, lib_version, latest_best_penalty)

GS_EPS = 0.5
SEED_BASE = 42
# Fallback-SA-Config (das getunte Ergebnis), falls keine sa_tuning-Summary da ist.
SA_FALLBACK = {"num_reads": 125, "num_sweeps": 16000, "cycle_max_iter": 5}

# Instanz-Spezifikation fuer RQ3: pro Gittergroesse eine Quote {Farbzahl: Anzahl}.
# Pro (Groesse, Farbzahl) werden die ANZAHL kleinsten SAT-loesbaren Versionen aus
# data/<size>/normal/v*.py gewaehlt (deterministisch, aufsteigend nach v-Nummer).
# Hier: ausschliesslich 6x6, 17 Instanzen ueber die Farbzahl gespreizt.
SELECTION_SPEC = {
    "6x6": {3: 1, 4: 4, 5: 4, 6: 4, 7: 4},
}


# ----------------------------------------------------------------------------
# Instanz-Auswahl (je (Groesse, Farbzahl) die kleinste SAT-loesbare Version)
# ----------------------------------------------------------------------------
def _version_num(stem):
    import re
    m = re.match(r"v(\d+)", stem)
    return int(m.group(1)) if m else 10 ** 9


def _sat_feasible(inst):
    """Echte SAT-Loesbarkeit. solve_sat gibt None bei infeasible zurueck;
    reference_solution NICHT (faellt still auf eine ungueltige SA-Konfig
    zurueck -> taugt nicht als Feasibility-Orakel)."""
    try:
        sol, _, _ = solve_sat(inst)
        return sol is not None
    except Exception:
        return False


def select_instances():
    """[(name, path, size, num_colors)] gemaess SELECTION_SPEC-Quote
    {Farbzahl: Anzahl}. Pro (Groesse, Farbzahl) die ANZAHL kleinsten
    SAT-loesbaren Versionen (aufsteigend nach v-Nummer). SAT-Check ueber
    reference_solution."""
    chosen = []
    for size, quota in SELECTION_SPEC.items():
        # alle vorhandenen Versionen dieser Groesse einlesen + nach Farbzahl
        # gruppieren
        by_nc = {}
        for f in sorted((ROOT / "data" / size / "normal").glob("v*.py"),
                        key=lambda p: _version_num(p.stem)):
            try:
                inst = load_instance(str(f))
            except Exception:
                continue
            by_nc.setdefault(inst.NUM_COLORS, []).append((f, inst))
        for nc, count in quota.items():
            picked = 0
            for f, inst in by_nc.get(nc, []):
                if picked >= count:
                    break
                if _sat_feasible(inst):                    # echt SAT-loesbar
                    chosen.append((f.stem,
                                   str(f.relative_to(ROOT)).replace("\\", "/"),
                                   size, nc))
                    picked += 1
            if picked < count:
                print(f"[!] {size}/{nc} Farben: nur {picked} von {count} "
                      f"SAT-loesbaren Instanzen gefunden")
    return chosen


# ----------------------------------------------------------------------------
# Config-Laden (SA getunt, Penalties)
# ----------------------------------------------------------------------------
def load_sa_config(encoding):
    """Getunte SA-Parameter (num_reads x num_sweeps) aus der neuesten
    sa_tuning_<enc>-Summary, sonst SA_FALLBACK. Gibt (cfg, src)."""
    cfg = dict(SA_FALLBACK)
    pattern = str(ROOT / "results" / f"sa_tuning_{encoding}" /
                  "_generalization" / "*" / "summary.json")
    for sp in reversed(sorted(glob.glob(pattern))):
        try:
            bc = json.loads(Path(sp).read_text(encoding="utf-8"))["best_config"]
        except Exception:
            continue
        cfg["num_reads"] = int(bc.get("num_reads") or cfg["num_reads"])
        cfg["num_sweeps"] = int(bc.get("num_sweeps") or cfg["num_sweeps"])
        cfg["cycle_max_iter"] = int(bc.get("cycle_max_iter_final")
                                    or cfg["cycle_max_iter"])
        if "A" in bc and "B" in bc:
            cfg["penalties_tuned"] = {"A": float(bc["A"]), "B": float(bc["B"]),
                                      "M": float(bc.get("M", 0.0))}
        return cfg, f"sa_tuning_{encoding} summary ({Path(sp).parent.name})"
    return cfg, f"SA-Defaults ({SA_FALLBACK['num_reads']}x{SA_FALLBACK['num_sweeps']})"


def load_penalties(encoding, pen_over):
    """Penalties (A,B,M): CLI-Override > penalty_tuning_<enc> > Abbruch."""
    best, src = latest_best_penalty(ROOT, encoding)
    if best is None and not pen_over:
        print(f"[X] keine Penalty (weder penalty_tuning_{encoding} noch --A/--B/--M). "
              f"Zuerst penalty_tuning_{encoding}/run.py.")
        sys.exit(1)
    A = pen_over.get("A", float(best["A"]) if best else 0.0)
    B = pen_over.get("B", float(best["B"]) if best else 0.0)
    M = pen_over.get("M", float(best.get("M", 0.0)) if best else 0.0)
    source = (f"penalty_tuning_{encoding} ({Path(src).parent.name})"
              if best else "CLI") + (" (+CLI)" if pen_over and best else "")
    return (A, B, M), source


# ----------------------------------------------------------------------------
# Aggregation + SA-Block
# ----------------------------------------------------------------------------
def approximation_ratio(energy, theo_min):
    if theo_min is None or theo_min == 0:
        return None
    return energy / theo_min


def prep_instance(inst, encoding, A, B, M, use_filter):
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


def run_sa(inst, encoding, allowed, A, B, M, sa_cfg, theo_min, num_runs):
    """num_runs SA-CEGAR-Laeufe -> volles Metrik-Set (CPU, qpu=0, chain_break=0)."""
    num_reads, num_sweeps = sa_cfg["num_reads"], sa_cfg["num_sweeps"]
    cycle_max_iter = sa_cfg["cycle_max_iter"]
    cycle_penalty = A
    runs = []
    reads_gs = reads_tot = 0
    e_weighted = 0.0
    best_energy = float("inf")
    best_solution, best_violations = None, []
    for r in range(num_runs):
        t0 = time.time()
        res = solve_run_cegar_sa(inst, encoding, A, B, M, allowed,
                                 num_reads, num_sweeps, SEED_BASE + r,
                                 cycle_penalty, cycle_max_iter)
        wall = time.time() - t0
        sol = res["solution"]
        viol = verify(inst, sol)
        cats = categorize_violations(viol)
        valid = len(viol) == 0
        # Read-Level-Verteilung der ersten CEGAR-Iteration (fuer Energie-
        # Histogramme + read-level p_gs). fe = distinkte Energien, fo = deren
        # Haeufigkeiten.
        fe, fo = res.get("first_iter_energies"), res.get("first_iter_occurrences")
        run_reads_tot = sum(fo) if fo else 0
        run_reads_gs = (sum(n for e, n in zip(fe, fo) if e <= theo_min + GS_EPS)
                        if (fe and theo_min is not None) else 0)
        runs.append({
            "run_index": r + 1, "energy": res["energy"], "wall_seconds": wall,
            "qpu_access_us": 0.0, "chain_break_fraction_best": 0.0,
            "chain_break_fraction_mean": 0.0, "chain_break_fraction_max": 0.0,
            "num_reads_effective": res["num_reads_effective"], "valid": valid,
            "n_violations": len(viol), "violation_categories": cats,
            "cycle_iterations": res.get("cycle_iterations"),
            "approximation_ratio": approximation_ratio(res["energy"], theo_min),
            # vollstaendige Read-Verteilung + abgeleitete read-level Groessen
            "read_energies": list(fe) if fe else [],
            "read_occurrences": list(fo) if fo else [],
            "p_gs_read": (run_reads_gs / run_reads_tot) if run_reads_tot else None,
            "mean_read_energy": (sum(e * n for e, n in zip(fe, fo)) / run_reads_tot
                                 if run_reads_tot else None),
        })
        if fe and theo_min is not None:
            reads_tot += run_reads_tot
            reads_gs += run_reads_gs
            e_weighted += sum(e * n for e, n in zip(fe, fo))
        if res["energy"] < best_energy:
            best_energy = res["energy"]
            best_solution, best_violations = sol, viol
        mark = "OK" if valid else f"{len(viol)}V"
        print(f"      [sa] Run {r+1:>2}/{num_runs} E={res['energy']:>8.0f} "
              f"wall={wall*1000:>7.0f}ms cyc_it={res.get('cycle_iterations')}  "
              f"[{mark}]")

    valid_runs = sum(1 for r in runs if r["valid"])
    success_rate = valid_runs / num_runs
    mean_wall_s = statistics.mean(r["wall_seconds"] for r in runs)
    p_gs_read = reads_gs / reads_tot if reads_tot else None
    resid = ((e_weighted / reads_tot - theo_min) / abs(theo_min)
             if (reads_tot and theo_min not in (None, 0)) else None)
    # Verstoss-Kategorien ueber alle Runs aufsummieren (fuer Stacked-Bar-Plots
    # Farbzahl -> Verstoss-Typ).
    viol_totals = {}
    for r in runs:
        for k, v in (r["violation_categories"] or {}).items():
            viol_totals[k] = viol_totals.get(k, 0) + v
    energies = [r["energy"] for r in runs]
    cyc_iters = [r["cycle_iterations"] for r in runs
                 if r["cycle_iterations"] is not None]
    analysis = analyze_runs(runs, best_energy)
    aggregate = {
        "best_energy": best_energy,
        "mean_energy": statistics.mean(energies),
        "median_energy": statistics.median(energies),
        "std_energy": statistics.pstdev(energies) if len(energies) > 1 else 0.0,
        "worst_energy": max(energies),
        "theoretical_min_energy": theo_min,
        "energy_gap_to_min": (best_energy - theo_min
                              if theo_min is not None else None),
        "approximation_ratio_best": approximation_ratio(best_energy, theo_min),
        "valid_runs": valid_runs, "total_runs": num_runs,
        "success_rate": success_rate,
        "success_rate_ci95_wilson": analysis["success"]["success_rate_ci95_wilson"],
        "ground_state_probability_run_level":
            analysis["energy"]["ground_state_probability"],
        "ground_state_probability_read_level": p_gs_read,
        "reads_ground_state": reads_gs, "reads_total": reads_tot,
        "residual_energy_normalized": resid,
        "tts_99_to_solution_wall_seconds": tts_99(mean_wall_s, success_rate),
        "mean_wall_seconds": mean_wall_s,
        "median_wall_seconds": statistics.median(r["wall_seconds"] for r in runs),
        "total_wall_seconds": sum(r["wall_seconds"] for r in runs),
        # Verstoss- + CEGAR-Statistik fuer weitere Plots
        "mean_violations": statistics.mean(r["n_violations"] for r in runs),
        "violation_category_totals": viol_totals,
        "mean_cycle_iterations": (statistics.mean(cyc_iters) if cyc_iters else None),
        "max_cycle_iterations": (max(cyc_iters) if cyc_iters else None),
    }
    return {"aggregate": aggregate, "per_run": runs, "analysis": analysis,
            "best_solution": ({f"{x},{y}": int(c)
                               for (x, y), c in best_solution.items()}
                              if best_solution else None),
            "best_violations": best_violations}


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def main():
    use_filter, overrides, positional = parse_cli(sys.argv[1:])
    num_runs = int(overrides.pop("num_runs", 10))
    qubo = overrides.pop("qubo", "both")
    encodings = list(ENCODINGS) if qubo == "both" else [qubo]
    encodings = [e for e in encodings if e in ENCODINGS]
    if not encodings:
        print(f"[X] --qubo={qubo} unbekannt (erlaubt: cell, edge, both)")
        sys.exit(1)
    reads_over = overrides.pop("num_reads", None)
    sweeps_over = overrides.pop("num_sweeps", None)
    resume_dir = overrides.pop("resume", None)
    do_analyze = "--no-analyze" not in positional
    do_visualize = "--no-visualize" not in positional
    pen_over = {k: float(overrides[k]) for k in ("A", "B", "M") if k in overrides}

    instances = select_instances()
    if not instances:
        print("[X] keine Instanzen ausgewaehlt.")
        sys.exit(1)

    # --resume: bestehende Ergebnisse laden, im selben Ordner weiterschreiben.
    done = {}
    if resume_dir:
        run_dir = Path(resume_dir)
        sp = run_dir / "summary.json"
        if not sp.exists():
            print(f"[X] --resume: keine summary.json in {run_dir}")
            sys.exit(1)
        done = json.loads(sp.read_text(encoding="utf-8")).get("results", {})
        print(f"[resume] geladen aus {run_dir.name}")
    else:
        run_dir = (ROOT / "results" / "phase_transitioning_sa" /
                   datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    run_dir.mkdir(parents=True, exist_ok=True)

    # Configs je Encoding
    cfgs = {}
    for enc in encodings:
        sa_cfg, sa_src = load_sa_config(enc)
        if reads_over is not None:
            sa_cfg["num_reads"] = int(reads_over)
        if sweeps_over is not None:
            sa_cfg["num_sweeps"] = int(sweeps_over)
        (A, B, M), pen_src = load_penalties(enc, pen_over)
        cfgs[enc] = {"sa": sa_cfg, "sa_src": sa_src, "A": A, "B": B, "M": M,
                     "pen_src": pen_src}

    print("=" * 72)
    print("phase_transitioning_sa - RQ3: optimale Terminal-Paar-Zahl (TTS) [0 QPU]")
    print("=" * 72)
    print(f"Output:    {run_dir}")
    print(f"Encodings: {encodings}")
    print(f"Instanzen: {len(instances)} (je eine pro Groesse x Farbzahl):")
    for name, rel, size, nc in instances:
        print(f"    {size}  {nc} Farben -> {name}")
    print(f"Runs:      {num_runs}/Instanz/Encoding, Filter={use_filter}")
    for enc in encodings:
        c = cfgs[enc]
        print(f"  [{enc}] A={c['A']:.0f} B={c['B']:.0f} M={c['M']:.0f} "
              f"reads={c['sa']['num_reads']} sweeps={c['sa']['num_sweeps']} "
              f"cyc_iter={c['sa']['cycle_max_iter']}  <- {c['sa_src']} / {c['pen_src']}")

    # results-Struktur: results[encoding][name] = block
    results = {enc: dict(done.get(enc, {})) for enc in encodings}
    meta = {"encodings": encodings, "num_runs": num_runs, "use_filter": use_filter,
            "instances": instances, "cfgs": cfgs, "spec": SELECTION_SPEC}

    total = len(encodings) * len(instances)
    idx = 0
    for enc in encodings:
        c = cfgs[enc]
        A, B, M = c["A"], c["B"], c["M"]
        for (name, rel, size, nc) in instances:
            idx += 1
            # Eindeutiger Key: Instanz-Namen kollidieren ueber Gittergroessen
            # hinweg (z.B. 5x5/v1 und 6x6/v1). Ohne (size, name) wuerde die eine
            # die andere ueberschreiben bzw. faelschlich als 'done' uebersprungen.
            key = f"{size}_{name}"
            if key in results[enc]:
                print(f"\n[{idx}/{total}] {enc} {name} ({size}, {nc}c)  "
                      f"[resume -> skip]")
                continue
            inst = load_instance(str(ROOT / rel))
            print(f"\n[{idx}/{total}] {enc} {name} ({size}, {nc} Farben / "
                  f"Terminal-Paare)")
            allowed, fstats, qstats, bqm, theo_min = prep_instance(
                inst, enc, A, B, M, use_filter)
            if theo_min is None:
                print("    [!] keine SAT-Referenz (theo_min/approx = n/a)")
            sa = run_sa(inst, enc, allowed, A, B, M, c["sa"], theo_min, num_runs)
            agg = sa["aggregate"]
            tts = agg["tts_99_to_solution_wall_seconds"]
            tts_s = f"{tts:.3f}s" if tts is not None else "inf (Erfolg 0)"
            print(f"    => success={agg['success_rate']:.2f} "
                  f"TTS_99(wall)={tts_s} "
                  f"mean_wall={agg['mean_wall_seconds']:.2f}s "
                  f"p_gs_read={agg['ground_state_probability_read_level']}")
            results[enc][key] = {
                "instance": {"name": name, "source": rel, "grid_size": size,
                             "grid_width": inst.WIDTH, "grid_height": inst.HEIGHT,
                             "num_cells": inst.WIDTH * inst.HEIGHT,
                             "num_colors": nc, "num_terminal_pairs": nc,
                             "num_endpoints": 2 * nc,
                             "terminal_fill_ratio": 2 * nc / (inst.WIDTH * inst.HEIGHT),
                             "sat_reference_found": theo_min is not None},
                "penalties": {"A": A, "B": B, "M": M},
                "config": {"num_reads": c["sa"]["num_reads"],
                           "num_sweeps": c["sa"]["num_sweeps"],
                           "cycle_max_iter": c["sa"]["cycle_max_iter"],
                           "param_source": c["sa_src"], "penalty_source": c["pen_src"]},
                "qubo": {
                    "num_total_variables": qstats["num_total_variables"],
                    "num_aux_variables": qstats["num_aux_variables"],
                    "num_quadratic_terms": qstats["num_quadratic_terms"],
                    "qubo_density": qstats["qubo_density"],
                    "num_variables_after_fixing": len(bqm.variables),
                    "num_quadratic_after_fixing": len(bqm.quadratic),
                },
                "preprocessing": {
                    "filter_used": use_filter,
                    "n_variables_before": fstats["n_variables_before"] if fstats else None,
                    "n_variables_after": fstats["n_variables_after"] if fstats else None,
                    "reduction_factor": fstats["reduction_factor"] if fstats else 1.0,
                },
                "aggregate": agg, "per_run": sa["per_run"],
                "analysis": sa["analysis"], "best_solution": sa["best_solution"],
                "best_violations": sa["best_violations"],
            }
            write_summary(run_dir, meta, results)

    write_summary(run_dir, meta, results)
    write_analysis(run_dir, results)
    write_phase_transition(run_dir, meta, results)

    print(f"\nSummary:  {run_dir / 'summary.json'}")
    if do_analyze:
        _run_script(SRC / "phase_transitioning_sa" / "analyze.py", run_dir)
    if do_visualize:
        _run_script(SRC / "phase_transitioning_sa" / "visualize.py", run_dir)


def _run_script(script, run_dir):
    try:
        subprocess.run([sys.executable, "-u", str(script), str(run_dir)],
                       check=False)
    except Exception as e:
        print(f"  [!] {script.name} fehlgeschlagen: {e}")


def write_summary(run_dir, meta, results):
    cfgs = meta["cfgs"]
    summary = {
        "metadata": {
            "experiment_name": "phase_transitioning_sa",
            "research_question":
                "RQ3 Phase Transition - beste Terminal-Paar-Zahl (Farben) bei "
                "fester Gittergroesse fuer minimale TTS_99 (SA, klassisch).",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "solver": "SimulatedAnnealing (dwave-samplers, CPU)",
            "encodings": meta["encodings"],
            "library": "dwave-samplers",
            "library_version": lib_version("dwave-samplers"),
            "source_module": "experiments/analyses/phase_transitioning_sa/run.py",
            "cycle_handling": "CEGAR (add_cycle_penalty), CPU",
            "primary_metric": "tts_99_to_solution_wall_seconds",
            "x_axis": "num_terminal_pairs (= num_colors)",
            "selection_spec": meta["spec"],
            "notes":
                "Je (Groesse, Farbzahl) genau EINE SAT-loesbare Instanz (kleinste "
                "Version). SA mit getunten Parametern, KEIN QPU/Embedding. "
                "TTS_99 wall-basiert (klassisch).",
        },
        "config": {
            "num_runs": meta["num_runs"], "filter_used": meta["use_filter"],
            "seed_base": SEED_BASE,
            "per_encoding": {enc: {
                "num_reads": cfgs[enc]["sa"]["num_reads"],
                "num_sweeps": cfgs[enc]["sa"]["num_sweeps"],
                "cycle_max_iter": cfgs[enc]["sa"]["cycle_max_iter"],
                "penalties": {"A": cfgs[enc]["A"], "B": cfgs[enc]["B"],
                              "M": cfgs[enc]["M"]},
                "param_source": cfgs[enc]["sa_src"],
                "penalty_source": cfgs[enc]["pen_src"]} for enc in meta["encodings"]},
        },
        "instances": [{"name": n, "source": rel, "grid_size": s, "num_colors": nc}
                      for (n, rel, s, nc) in meta["instances"]],
        "results": results,
    }
    (run_dir / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")


def write_analysis(run_dir, results):
    analysis = {}
    for enc, per in results.items():
        analysis[enc] = {name: blk.get("analysis") for name, blk in per.items()}
    (run_dir / "analysis.json").write_text(
        json.dumps(analysis, indent=2), encoding="utf-8")


def write_phase_transition(run_dir, meta, results):
    """RQ3-Kernauswertung: je (Encoding, Gittergroesse) die Farbzahl mit
    minimaler TTS_99 (das 'Optimum' der Phasenuebergangs-Kurve) + die volle
    Kurve (Farbzahl -> TTS/success/mean_wall)."""
    out = {"research_question": "RQ3 - beste Terminal-Paar-Zahl je Gittergroesse "
                                "(min TTS_99)", "per_encoding": {}}
    for enc, per in results.items():
        by_size = {}
        for name, blk in per.items():
            inst = blk["instance"]
            agg = blk["aggregate"]
            by_size.setdefault(inst["grid_size"], []).append({
                "instance": inst["name"],
                "num_colors": inst["num_colors"],
                "num_terminal_pairs": inst["num_terminal_pairs"],
                "terminal_fill_ratio": inst["terminal_fill_ratio"],
                "tts_99_wall": agg["tts_99_to_solution_wall_seconds"],
                "success_rate": agg["success_rate"],
                "success_rate_ci95_wilson": agg["success_rate_ci95_wilson"],
                "mean_wall_seconds": agg["mean_wall_seconds"],
                "median_wall_seconds": agg["median_wall_seconds"],
                "p_gs_read": agg["ground_state_probability_read_level"],
                "p_gs_run": agg["ground_state_probability_run_level"],
                "best_energy": agg["best_energy"],
                "mean_energy": agg["mean_energy"],
                "energy_gap_to_min": agg["energy_gap_to_min"],
                "residual_energy_normalized": agg["residual_energy_normalized"],
                "approximation_ratio_best": agg["approximation_ratio_best"],
                "mean_violations": agg["mean_violations"],
                "mean_cycle_iterations": agg["mean_cycle_iterations"],
                "vars_after_fixing": blk["qubo"]["num_variables_after_fixing"],
                "quad_after_fixing": blk["qubo"]["num_quadratic_after_fixing"],
            })
        size_opt = {}
        for size, curve in by_size.items():
            curve.sort(key=lambda d: d["num_colors"])
            # Optimum: kleinste endliche TTS_99 (Erfolg>0). Falls keine endlich,
            # Rueckfall auf hoechste success_rate.
            finite = [d for d in curve if d["tts_99_wall"] not in (None,)
                      and d["tts_99_wall"] != float("inf")
                      and d["success_rate"] > 0]
            if finite:
                best = min(finite, key=lambda d: d["tts_99_wall"])
                crit = "min_tts_99_wall"
            else:
                best = max(curve, key=lambda d: d["success_rate"])
                crit = "max_success_rate (keine endliche TTS)"
            size_opt[size] = {
                "best_num_colors": best["num_colors"],
                "best_num_terminal_pairs": best["num_terminal_pairs"],
                "criterion": crit,
                "best_tts_99_wall": best["tts_99_wall"],
                "best_success_rate": best["success_rate"],
                "curve": curve,
            }
        out["per_encoding"][enc] = size_opt
    (run_dir / "phase_transition.json").write_text(
        json.dumps(out, indent=2), encoding="utf-8")
    # kompakte Konsolen-Zusammenfassung
    print("\n" + "=" * 60)
    print("RQ3 - Optimale Terminal-Paar-Zahl je Gittergroesse (min TTS_99 wall):")
    for enc, so in out["per_encoding"].items():
        print(f"  [{enc}]")
        for size, o in sorted(so.items()):
            print(f"    {size}: beste Farbzahl = {o['best_num_colors']} "
                  f"(TTS_99={o['best_tts_99_wall']}, "
                  f"success={o['best_success_rate']:.2f}, {o['criterion']})")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[Abbruch] Teil-Ergebnisse stehen in summary.json (via --resume "
              "fortsetzbar).")
        sys.exit(130)
