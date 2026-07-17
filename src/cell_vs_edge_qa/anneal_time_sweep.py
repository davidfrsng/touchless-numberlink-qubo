"""anneal_time_sweep - TTS_99 ueber die Annealing-Zeit, EINE Instanz, BEIDE Encodings.

Faehrt fuer EINE feste Instanz und BEIDE Encodings (cell + edge) einen Sweep ueber
verschiedene Annealing-Zeiten (forward, standard schedule) und misst pro Anneal-Zeit
num_runs CEGAR-QA-Laeufe. Alle uebrigen Parameter (Penalties, cs_prefactor, num_reads,
CEGAR) sind die getunten Werte aus run.py (HARDCODED) und werden NICHT veraendert -
isoliert also den Effekt der Annealing-Zeit.

Das Embedding wird pro Encoding EINMAL klassisch (0 QPU) gewaehlt und ueber ALLE
Anneal-Zeiten wiederverwendet (die Anneal-Zeit aendert das QUBO nicht -> gleiches
Embedding -> fairer Vergleich, keine Embedding-Varianz zwischen den Punkten).

Default-Instanz: 6x6_v19 (cell mc4 ~50%, edge mc3 ~90%; kurze Chains -> der Engpass
ist die Annealing-Dynamik, nicht Chain-Breaks; cell sitzt bei ~50% -> maximal
empfindlich fuer die Anneal-Zeit).

Metrik: TTS_99 (run-level success_rate, QPU- UND wall-basiert) je Anneal-Zeit. read-
level p_gs + normierte Residual-Energie werden zusaetzlich gespeichert (feineres
Signal). Plot (TTS_99 vs Anneal-Zeit, beide Encodings, OHNE Titel) nach results/ und
in den Thesis-pictures-Ordner.

Aufruf:
  python anneal_time_sweep.py [instance] [--num_runs=N] [--encodings=cell,edge]
                              [--no-filter] [--anneal_times=5,10,20,...]

QPU-Schaetzung wird vor dem Lauf geloggt.
"""
import sys
import os
import json
import time
import statistics
from datetime import datetime, date
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP_DIR = HERE.parents[1] / "experiments" / "cell_vs_edge_qa"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(EXP_DIR))  # run.py (Experiment-Ordner) als Helfer-Quelle

# Helfer + Konstanten aus run.py wiederverwenden (gleiche Pipeline, kein Dup).
from run import (  # noqa: E402
    ROOT, SRC, SOLVER_NAME, GS_EPS, EMBEDDING_SEEDS, HARDCODED,
    select_best_embedding, build_sample_kwargs_forward, approximation_ratio)

# src-Imports (run.py hat die sys.path bereits gesetzt)
from sa_solver_easy import load_instance  # noqa: E402
from qubo import (  # noqa: E402
    qubo_stats, build_bqm_fixed, theoretical_min_energy, reference_solution,
    ENCODINGS)
from solution_verifier import verify  # noqa: E402
from analyze import analyze_runs  # noqa: E402
from benchmark_stats import categorize_violations, tts_99  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter, filter_stats)
from sampling import (  # noqa: E402
    solve_run_penalty_resilient as solve_run_penalty)
from experiment_utils import parse_cli, lib_version, resolve_instance_arg  # noqa: E402
import qpu_budget  # noqa: E402

from dwave.system import DWaveSampler  # noqa: E402

DEFAULT_INSTANCE = "data/6x6/normal/v19.py"
DEFAULT_INSTANCE_VERSION = {"4x4": "v1", "5x5": "v1", "6x6": "v4", "7x7": "v1",
                            "8x8": "v1"}
ANNEAL_TIMES_US = [5, 10, 20, 30, 40, 50, 75, 100, 150, 200, 350, 500, 750,
                   1000, 1500, 2000]

# Thesis-pictures-Ordner (zusaetzlich zu results/), wie die uebrigen BA-Plots.
PICTURES_DIR = (ROOT.parent / "bachelor_thesis" / "mdsg_latex_10062012" /
                "text" / "pictures")


def estimate_qpu_seconds(anneal_times, num_reads, num_runs, n_enc,
                         cegar_iters=1):
    """Konservative QPU-Schaetzung (D-Wave: prog + num_reads*(anneal+overhead)).
    Per-Sample-Overhead (readout+delay) ~130us, Programmierung ~16ms - kalibriert
    am dokumentierten ~0.55s/Call bei 2000us/250 reads. cegar_iters = angenommene
    QPU-Calls pro Run (1=best case, bis 5=worst)."""
    prog_us = 16000.0
    overhead_us = 130.0
    per_anneal = sum(prog_us + num_reads * (a + overhead_us)
                     for a in anneal_times)
    return per_anneal * num_runs * n_enc * cegar_iters / 1e6


def build_encoding_context(name, inst, encoding, ref_sol, cfg, base, use_filter):
    """Filter -> QUBO -> theo_min -> bestes Embedding (EINMAL, 0 QPU). Gibt ein
    Kontext-Dict zurueck, das ueber alle Anneal-Zeiten wiederverwendet wird."""
    A, B, M = cfg["A"], cfg["B"], cfg["M"]
    allowed = None
    fstats = None
    if use_filter:
        allowed = endpoint_color_filter(inst)
        allowed = manhattan_distance_filter(inst, allowed)
        allowed = degree_consistency_filter(inst, allowed)
        fstats = filter_stats(inst, allowed)

    qstats = qubo_stats(inst, encoding=encoding, A=A, B=B, M=M, allowed=allowed)
    bqm = build_bqm_fixed(inst, encoding=encoding, A=A, B=B, M=M, allowed=allowed)
    theo_min = None
    if ref_sol is not None:
        try:
            theo_min = theoretical_min_energy(bqm, inst, encoding, ref_sol, allowed)
        except Exception as e:
            print(f"    [!] theo_min nicht berechenbar ({e})")

    emb, emb_metrics, emb_seed, emb_wall = select_best_embedding(
        bqm, base, EMBEDDING_SEEDS)
    if emb is None:
        print(f"    [X] {name}/{encoding}: kein gueltiges Embedding")
        return None
    print(f"    Embedding: seed={emb_seed} qubits={emb_metrics['physical_qubits']} "
          f"max_chain={emb_metrics['max_chain_length']} "
          f"mean={emb_metrics['mean_chain_length']:.2f}  ({emb_wall*1000:.0f} ms)")
    return {
        "A": A, "B": B, "M": M, "allowed": allowed, "bqm": bqm,
        "theo_min": theo_min, "embedding": emb, "emb_metrics": emb_metrics,
        "emb_seed": emb_seed, "qstats": qstats, "fstats": fstats,
    }


def measure_point(inst, encoding, ctx, cfg, anneal_us, base, qpu_solver_name,
                  num_runs, run_dir):
    """num_runs CEGAR-QA-Laeufe bei FESTER Anneal-Zeit. Gibt die Aggregat-Metriken
    fuer EINEN Sweep-Punkt zurueck."""
    A, B, M = ctx["A"], ctx["B"], ctx["M"]
    theo_min = ctx["theo_min"]
    anneal_cfg = {"mode": "standard", "annealing_time_us": anneal_us}
    sample_kwargs = build_sample_kwargs_forward(
        anneal_cfg, cfg["num_reads"], cfg["cs_prefactor"])
    cycle_penalty = A
    cycle_max_iter = cfg["cycle_max_iter"]

    runs = []
    reads_gs = reads_tot = 0
    e_weighted = 0.0
    best_energy = float("inf")
    for r in range(num_runs):
        t0 = time.time()
        res = solve_run_penalty(inst, encoding, A, B, M, ctx["allowed"],
                                base, ctx["embedding"], sample_kwargs,
                                cycle_penalty, cycle_max_iter,
                                EMBEDDING_SEEDS[0] + r)
        wall = time.time() - t0
        viol = verify(inst, res["solution"])
        cats = categorize_violations(viol)
        valid = len(viol) == 0
        runs.append({
            "run_index": r + 1, "energy": res["energy"], "wall_seconds": wall,
            "qpu_access_us": res["qpu_us"],
            "chain_break_fraction_best": res["cbf_best"],
            "chain_break_fraction_mean": res["cbf_mean"],
            "chain_break_fraction_max": res["cbf_max"],
            "valid": valid, "n_violations": len(viol),
            "violation_categories": cats,
            "cycle_iterations": res.get("cycle_iterations"),
            "approximation_ratio": approximation_ratio(res["energy"], theo_min),
        })
        fe = res.get("first_iter_energies")
        fo = res.get("first_iter_occurrences")
        if fe and theo_min is not None:
            reads_tot += sum(fo)
            reads_gs += sum(n for e, n in zip(fe, fo) if e <= theo_min + GS_EPS)
            e_weighted += sum(e * n for e, n in zip(fe, fo))
        best_energy = min(best_energy, res["energy"])
        qpu_budget.update(ROOT, res["qpu_us"], qpu_solver_name, run_dir,
                          num_calls=res.get("cycle_iterations") or 1)
        mark = "OK" if valid else f"{len(viol)}V"
        print(f"      Run {r+1:>2}/{num_runs} E={res['energy']:>8.0f} "
              f"qpu={res['qpu_us']/1000:>6.0f}ms cbf={res['cbf_max']*100:>4.1f}% "
              f"cyc_it={res.get('cycle_iterations')}  [{mark}]")

    valid_runs = sum(1 for r in runs if r["valid"])
    success_rate = valid_runs / num_runs
    mean_qpu_s = statistics.mean(r["qpu_access_us"] for r in runs) / 1e6
    mean_wall_s = statistics.mean(r["wall_seconds"] for r in runs)
    p_gs_read = reads_gs / reads_tot if reads_tot else None
    resid = ((e_weighted / reads_tot - theo_min) / abs(theo_min)
             if (reads_tot and theo_min not in (None, 0)) else None)
    analysis = analyze_runs(runs, best_energy)
    return {
        "annealing_time_us": anneal_us,
        "valid_runs": valid_runs, "total_runs": num_runs,
        "success_rate": success_rate,
        "success_rate_ci95_wilson":
            analysis["success"]["success_rate_ci95_wilson"],
        "best_energy": best_energy,
        "mean_energy": statistics.mean(r["energy"] for r in runs),
        "energy_gap_to_min": (best_energy - theo_min
                              if theo_min is not None else None),
        "ground_state_probability_read_level": p_gs_read,
        "residual_energy_normalized": resid,
        "tts_99_qpu_seconds": tts_99(mean_qpu_s, success_rate),
        "tts_99_wall_seconds": tts_99(mean_wall_s, success_rate),
        "mean_qpu_seconds": mean_qpu_s,
        "mean_wall_seconds": mean_wall_s,
        "mean_chain_break_fraction_max":
            analysis["chain_quality"]["mean_chain_break_fraction_max"],
        "mean_cycle_iterations": statistics.mean(
            (r["cycle_iterations"] or 0) for r in runs),
        "per_run": runs,
    }


def main():
    use_filter, overrides, positional = parse_cli(sys.argv[1:])
    num_runs = int(overrides.pop("num_runs", 10))
    encodings = overrides.pop("encodings", "cell,edge").split(",")
    encodings = [e.strip() for e in encodings if e.strip() in ENCODINGS]
    anneal_times = overrides.pop("anneal_times", None)
    if anneal_times:
        anneal_times = [int(x) for x in str(anneal_times).split(",") if x]
    else:
        anneal_times = ANNEAL_TIMES_US
    positional = [p for p in positional if not p.startswith("--")]
    inst_arg = positional[0] if positional else DEFAULT_INSTANCE
    inst_path = resolve_instance_arg(inst_arg, DEFAULT_INSTANCE_VERSION, ROOT)
    name = Path(inst_path).stem
    inst = load_instance(inst_path)

    token = os.environ.get("DWAVE_API_TOKEN")
    if not token or token == "PUT_YOUR_TOKEN_HERE":
        print("[X] DWAVE_API_TOKEN nicht gefunden.")
        sys.exit(1)

    cfgs = {}
    for enc in encodings:
        c = dict(HARDCODED[enc])
        c["anneal"] = dict(HARDCODED[enc]["anneal"])
        cfgs[enc] = c
    num_reads = cfgs[encodings[0]]["num_reads"]

    est_best = estimate_qpu_seconds(anneal_times, num_reads, num_runs,
                                    len(encodings), cegar_iters=1)
    est_worst = estimate_qpu_seconds(anneal_times, num_reads, num_runs,
                                     len(encodings),
                                     cegar_iters=cfgs[encodings[0]]["cycle_max_iter"])

    run_dir = (ROOT / "results" / "anneal_time_sweep" /
               f"{name}_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}")
    run_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 72)
    print("anneal_time_sweep - TTS_99 ueber die Annealing-Zeit (forward QA, CEGAR)")
    print("=" * 72)
    print(f"Instanz:   {name} ({inst.WIDTH}x{inst.HEIGHT}, {inst.NUM_COLORS} Farben)")
    print(f"Encodings: {encodings}")
    print(f"Anneal-Zeiten [us]: {anneal_times}")
    print(f"Runs:      {num_runs}/Anneal-Zeit/Encoding, num_reads={num_reads}, "
          f"Filter={use_filter}")
    print(f"QPU-Schaetzung: ~{est_best:.0f} s (1 CEGAR-Iter) bis "
          f"~{est_worst:.0f} s (worst case {cfgs[encodings[0]]['cycle_max_iter']} "
          f"Iter)")
    print(f"Output:    {run_dir}")

    print(f"\nVerbinde zu DWaveSampler ({SOLVER_NAME})...")
    base = DWaveSampler(token=token, solver=SOLVER_NAME)
    qpu_solver_name = base.solver.name
    topology = base.properties.get("topology", {}).get("type", "?")
    print(f"  Solver: {qpu_solver_name} (topology: {topology})")

    ref_sol = reference_solution(inst)
    if ref_sol is None:
        print("    [!] keine SAT-Referenz (theo_min/p_gs/resid = n/a)")

    results = {enc: {"sweep": [], "context": None} for enc in encodings}
    for enc in encodings:
        print(f"\n--- {enc} ---")
        ctx = build_encoding_context(name, inst, enc, ref_sol, cfgs[enc],
                                     base, use_filter)
        if ctx is None:
            results[enc]["embedding_failed"] = True
            continue
        results[enc]["context"] = {
            "penalties": {"A": ctx["A"], "B": ctx["B"], "M": ctx["M"]},
            "cs_prefactor": cfgs[enc]["cs_prefactor"],
            "num_reads": cfgs[enc]["num_reads"],
            "cycle_max_iter": cfgs[enc]["cycle_max_iter"],
            "theo_min": ctx["theo_min"],
            "embedding": {**ctx["emb_metrics"], "chosen_seed": ctx["emb_seed"]},
            "qubo": {
                "num_total_variables": ctx["qstats"]["num_total_variables"],
                "num_variables_after_fixing": len(ctx["bqm"].variables),
                "num_quadratic_after_fixing": len(ctx["bqm"].quadratic),
            },
        }
        for a in anneal_times:
            print(f"  [anneal={a} us]")
            pt = measure_point(inst, enc, ctx, cfgs[enc], a, base,
                               qpu_solver_name, num_runs, run_dir)
            print(f"    -> success={pt['success_rate']:.2f} "
                  f"TTS99(qpu)={pt['tts_99_qpu_seconds']} "
                  f"p_gs_read={pt['ground_state_probability_read_level']}")
            results[enc]["sweep"].append(pt)
            write_summary(run_dir, name, inst, encodings, anneal_times, num_runs,
                          use_filter, qpu_solver_name, topology, cfgs, results)

    write_summary(run_dir, name, inst, encodings, anneal_times, num_runs,
                  use_filter, qpu_solver_name, topology, cfgs, results)
    print(f"\n  {qpu_budget.format_summary(qpu_budget.load(ROOT))}")
    print(f"\nSummary:  {run_dir / 'summary.json'}")

    try:
        make_plot(run_dir, name, encodings, results)
    except Exception as e:
        print(f"  [!] Plot fehlgeschlagen: {e}")


def make_plot(run_dir, name, encodings, results):
    """TTS_99(QPU) vs Annealing-Zeit, beide Encodings, OHNE Titel. log-log.
    Speichert in run_dir UND in den Thesis-pictures-Ordner."""
    sys.path.insert(0, str(SRC))
    try:
        import theme
        theme.apply()
    except Exception:
        pass
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = {"cell": "#d62728", "edge": "#1f77b4"}
    markers = {"cell": "o", "edge": "s"}
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for enc in encodings:
        sweep = results.get(enc, {}).get("sweep", [])
        if not sweep:
            continue
        xs = [p["annealing_time_us"] for p in sweep
              if p["tts_99_qpu_seconds"] is not None]
        ys = [p["tts_99_qpu_seconds"] for p in sweep
              if p["tts_99_qpu_seconds"] is not None]
        if xs:
            ax.plot(xs, ys, marker=markers[enc], color=colors[enc],
                    label=f"{enc}", linewidth=1.8, markersize=6,
                    markeredgecolor="black", markeredgewidth=0.5)
        # success=0 -> TTS undefiniert: als offene Marker am oberen Rand andeuten
        xs_inf = [p["annealing_time_us"] for p in sweep
                  if p["tts_99_qpu_seconds"] is None]
        if xs_inf and ys:
            top = max(ys) * 1.6
            ax.plot(xs_inf, [top] * len(xs_inf), marker=markers[enc],
                    color=colors[enc], linestyle="none", markersize=6,
                    markerfacecolor="none", markeredgecolor=colors[enc],
                    label=f"{enc} (TTS=inf, success=0)")

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("annealing time [us]")
    ax.set_ylabel("TTS$_{99}$ (QPU) [s]")
    ax.grid(True, which="both", linestyle=":", linewidth=0.6, alpha=0.6)
    ax.legend(frameon=True)
    fig.tight_layout()

    out = run_dir / f"anneal_time_sweep_{name}.png"
    fig.savefig(out, dpi=160, facecolor="white")
    print(f"Plot:     {out}")
    try:
        PICTURES_DIR.mkdir(parents=True, exist_ok=True)
        pic = PICTURES_DIR / f"anneal_time_sweep_{name}.png"
        fig.savefig(pic, dpi=160, facecolor="white")
        print(f"Plot:     {pic}")
    except Exception as e:
        print(f"  [!] Kopie in pictures/ fehlgeschlagen: {e}")
    plt.close(fig)


def write_summary(run_dir, name, inst, encodings, anneal_times, num_runs,
                  use_filter, qpu_solver_name, topology, cfgs, results):
    summary = {
        "metadata": {
            "experiment_name": "anneal_time_sweep",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "solver": "QuantumAnnealing", "anneal_family": "forward standard",
            "library": "dwave-system",
            "library_version": lib_version("dwave-system"),
            "qpu_solver": qpu_solver_name, "qpu_topology": topology,
            "source_module":
                "experiments/cell_vs_edge_qa/anneal_time_sweep.py",
            "instance": name,
            "grid": f"{inst.WIDTH}x{inst.HEIGHT}", "num_colors": inst.NUM_COLORS,
            "encodings": encodings, "anneal_times_us": anneal_times,
            "note": ("Anneal-Zeit aendert das QUBO NICHT -> pro Encoding EIN "
                     "Embedding ueber alle Punkte (kein Embedding-Confound). "
                     "TTS_99 aus run-level success_rate."),
        },
        "config": {
            "num_runs": num_runs, "filter_used": use_filter,
            "embedding_seeds": EMBEDDING_SEEDS,
            "per_encoding": {enc: {
                "A": cfgs[enc]["A"], "B": cfgs[enc]["B"], "M": cfgs[enc]["M"],
                "cs_prefactor": cfgs[enc]["cs_prefactor"],
                "num_reads": cfgs[enc]["num_reads"],
                "cycle_max_iter": cfgs[enc]["cycle_max_iter"],
            } for enc in encodings},
        },
        "results": results,
    }
    (run_dir / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[Abbruch] QPU-Budget ist nach jedem Call verbucht; "
              "Teil-Ergebnisse stehen in summary.json.")
        sys.exit(130)
