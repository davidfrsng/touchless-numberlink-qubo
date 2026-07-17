"""anneal_aux_sweep - Rosenberg-Aux-Breaks ueber die Annealing-Zeit (cell).

IDENTISCHES Setup wie anneal_time_sweep (gleiche Instanz, gleiche Anneal-Zeiten,
gleiche getunte Parameter, gleiche num_runs, gleiches CEGAR) - misst aber NICHT
die Spielregel-Verstoesse, sondern wie oft der Annealer die Rosenberg-Aux-Bedingung
verletzt:  y != x_a AND x_b.

Hintergrund: im Cell-Encoding stecken die Hilfsvariablen (Rosenberg) AUSSCHLIESSLICH
im kubisch->quadratisch reduzierten Grad-Term H_deg. Jede Aux y kodiert ein Produkt
x_{a,c}*x_{b,c} zweier Nachbarn. Ein "Aux-Break" (y != x_a*x_b) ist der direkte,
encoding-interne Defekt des Aux-Terms - unabhaengig davon, ob er sich als Spielregel-
Verstoss zeigt. Das Edge-Encoding hat KEINE Aux -> Aux-Breaks ≡ 0 (per Konstruktion,
kein QPU noetig).

Gemessen pro (Anneal-Zeit): mittlere/median/beste Aux-Breaks pro Run (auf dem besten
Sample je Run, = dasselbe Sample wie best_energy), Aux-Break-Anteil (breaks/#aux),
zusaetzlich success_rate als Kontext. Plot (Aux-Breaks vs Anneal-Zeit, cell-Linie +
edge≡0-Referenz, OHNE Titel) -> results/anneal_time_sweep/ + Thesis-pictures.

Aufruf:
  python anneal_aux_sweep.py [instance] [--num_runs=N] [--encodings=cell]
                             [--no-filter] [--anneal_times=5,10,...]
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

# identische Bausteine wie der Anneal-Time-Sweep
from run import (  # noqa: E402
    ROOT, SRC, SOLVER_NAME, EMBEDDING_SEEDS, HARDCODED,
    build_sample_kwargs_forward)
from anneal_time_sweep import (  # noqa: E402
    DEFAULT_INSTANCE, DEFAULT_INSTANCE_VERSION, ANNEAL_TIMES_US,
    PICTURES_DIR, estimate_qpu_seconds, build_encoding_context)

from sa_solver_easy import load_instance  # noqa: E402
from qubo import reference_solution, ENCODINGS  # noqa: E402
from qubo.qubo_cell import enumerate_cell_aux  # noqa: E402
from solution_verifier import verify  # noqa: E402
from sampling import solve_run_penalty_resilient as solve_run_penalty  # noqa: E402
from experiment_utils import parse_cli, lib_version, resolve_instance_arg  # noqa: E402
import qpu_budget  # noqa: E402

from dwave.system import DWaveSampler  # noqa: E402


def _endpoint_color_map(inst):
    """{(x,y): color} aller Terminal-Zellen (fuer die fixierten Endpunkt-Werte)."""
    return {(x, y): c for c, pts in inst.ENDPOINTS.items() for (x, y) in pts}


def count_aux_breaks(inst, aux_map, ep_colors, sample):
    """Zaehlt Rosenberg-Aux-Breaks im Sample: y != x_a AND x_b.
    x_a/x_b sind Nachbar-Zell-Farbvariablen; fixierte Endpunkte (nicht im Sample)
    bekommen ihren fixen Wert (1 = eigene Farbe, sonst 0). Rueckgabe (breaks, n_aux)."""
    WIDTH = inst.WIDTH

    def xval(cell_idx, c):
        x, y = cell_idx % WIDTH, cell_idx // WIDTH
        if (x, y) in ep_colors:                 # fixierter Endpunkt
            return 1 if ep_colors[(x, y)] == c else 0
        return int(sample.get(inst.variable_index(x, y, c), 0))

    breaks = 0
    for (a_idx, b_idx, c), yid in aux_map.items():
        y = int(sample.get(yid, 0))
        if y != (xval(a_idx, c) * xval(b_idx, c)):
            breaks += 1
    return breaks, len(aux_map)


def measure_point_aux(inst, encoding, ctx, cfg, anneal_us, base,
                      qpu_solver_name, num_runs, run_dir, aux_map, ep_colors):
    """num_runs CEGAR-QA-Laeufe bei FESTER Anneal-Zeit (identisch zum Anneal-Time-
    Sweep) -> Aux-Break-Statistik je Run (auf dem besten Sample)."""
    A, B, M = ctx["A"], ctx["B"], ctx["M"]
    anneal_cfg = {"mode": "standard", "annealing_time_us": anneal_us}
    sample_kwargs = build_sample_kwargs_forward(
        anneal_cfg, cfg["num_reads"], cfg["cs_prefactor"])
    cycle_penalty = A
    cycle_max_iter = cfg["cycle_max_iter"]

    breaks_per_run, valid_runs = [], 0
    for r in range(num_runs):
        res = solve_run_penalty(inst, encoding, A, B, M, ctx["allowed"], base,
                                ctx["embedding"], sample_kwargs, cycle_penalty,
                                cycle_max_iter, EMBEDDING_SEEDS[0] + r)
        nb, n_aux = count_aux_breaks(inst, aux_map, ep_colors, res["sample"])
        breaks_per_run.append(nb)
        valid = len(verify(inst, res["solution"])) == 0
        valid_runs += int(valid)
        qpu_budget.update(ROOT, res["qpu_us"], qpu_solver_name, run_dir,
                          num_calls=res.get("cycle_iterations") or 1)
        print(f"      Run {r+1:>2}/{num_runs} aux_breaks={nb:>3}/{n_aux} "
              f"qpu={res['qpu_us']/1000:>6.0f}ms cyc_it={res.get('cycle_iterations')} "
              f"[{'OK' if valid else 'inv'}]")

    n_aux = len(aux_map)
    return {
        "annealing_time_us": anneal_us,
        "num_aux": n_aux,
        "mean_aux_breaks": statistics.mean(breaks_per_run),
        "median_aux_breaks": statistics.median(breaks_per_run),
        "min_aux_breaks": min(breaks_per_run),
        "max_aux_breaks": max(breaks_per_run),
        "mean_aux_break_fraction": (statistics.mean(breaks_per_run) / n_aux
                                    if n_aux else 0.0),
        "success_rate": valid_runs / num_runs,
        "aux_breaks_per_run": breaks_per_run,
    }


def main():
    use_filter, overrides, positional = parse_cli(sys.argv[1:])
    num_runs = int(overrides.pop("num_runs", 10))
    encodings = overrides.pop("encodings", "cell,edge").split(",")
    encodings = [e.strip() for e in encodings if e.strip() in ENCODINGS]
    anneal_times = overrides.pop("anneal_times", None)
    anneal_times = ([int(x) for x in str(anneal_times).split(",") if x]
                    if anneal_times else ANNEAL_TIMES_US)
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
    # nur cell sampelt QPU (edge hat keine Aux -> ≡0, analytisch)
    sampling_encs = [e for e in encodings if e == "cell"]
    est_best = estimate_qpu_seconds(anneal_times, num_reads, num_runs,
                                    len(sampling_encs), 1)
    est_worst = estimate_qpu_seconds(anneal_times, num_reads, num_runs,
                                     len(sampling_encs),
                                     cfgs[sampling_encs[0]]["cycle_max_iter"]
                                     if sampling_encs else 1)

    run_dir = (ROOT / "results" / "anneal_time_sweep" /
               f"aux_{name}_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}")
    run_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 72)
    print("anneal_aux_sweep - Rosenberg-Aux-Breaks ueber die Annealing-Zeit")
    print("=" * 72)
    print(f"Instanz:   {name} ({inst.WIDTH}x{inst.HEIGHT}, {inst.NUM_COLORS} Farben)")
    print(f"Encodings: {encodings}  (QPU nur fuer {sampling_encs}; edge≡0 analytisch)")
    print(f"Anneal-Zeiten [us]: {anneal_times}")
    print(f"Runs:      {num_runs}/Anneal-Zeit, num_reads={num_reads}, Filter={use_filter}")
    print(f"QPU-Schaetzung: ~{est_best:.0f} s (1 CEGAR-Iter) bis ~{est_worst:.0f} s "
          f"(worst case)")
    print(f"Output:    {run_dir}")

    print(f"\nVerbinde zu DWaveSampler ({SOLVER_NAME})...")
    base = DWaveSampler(token=token, solver=SOLVER_NAME)
    qpu_solver_name = base.solver.name
    topology = base.properties.get("topology", {}).get("type", "?")
    print(f"  Solver: {qpu_solver_name} (topology: {topology})")

    ref_sol = reference_solution(inst)
    ep_colors = _endpoint_color_map(inst)
    results = {}

    for enc in encodings:
        print(f"\n--- {enc} ---")
        if enc == "edge":
            # Edge-Encoding hat KEINE Aux (kein Rosenberg) -> Aux-Breaks ≡ 0,
            # kein QPU noetig. Als Negativ-Kontrolle (flache 0-Linie) ablegen.
            print("    Edge hat keine Aux-Variablen (kein Rosenberg) -> "
                  "aux_breaks ≡ 0, kein QPU.")
            results[enc] = {"no_aux": True,
                            "sweep": [{"annealing_time_us": a, "num_aux": 0,
                                       "mean_aux_breaks": 0.0,
                                       "mean_aux_break_fraction": 0.0}
                                      for a in anneal_times]}
            continue
        ctx = build_encoding_context(name, inst, enc, ref_sol, cfgs[enc],
                                     base, use_filter)
        if ctx is None:
            results[enc] = {"embedding_failed": True}
            continue
        aux_map = enumerate_cell_aux(inst, ctx["allowed"])
        print(f"    #Rosenberg-Aux (nach Filter): {len(aux_map)}")
        results[enc] = {"num_aux": len(aux_map),
                        "embedding": {**ctx["emb_metrics"],
                                      "chosen_seed": ctx["emb_seed"]},
                        "sweep": []}
        for a in anneal_times:
            print(f"  [anneal={a} us]")
            pt = measure_point_aux(inst, enc, ctx, cfgs[enc], a, base,
                                   qpu_solver_name, num_runs, run_dir,
                                   aux_map, ep_colors)
            print(f"    -> mean_aux_breaks={pt['mean_aux_breaks']:.2f}/"
                  f"{pt['num_aux']} ({pt['mean_aux_break_fraction']*100:.1f}%) "
                  f"success={pt['success_rate']:.2f}")
            results[enc]["sweep"].append(pt)
            write_summary(run_dir, name, inst, encodings, anneal_times,
                          num_runs, use_filter, qpu_solver_name, topology,
                          cfgs, results)

    write_summary(run_dir, name, inst, encodings, anneal_times, num_runs,
                  use_filter, qpu_solver_name, topology, cfgs, results)
    print(f"\n  {qpu_budget.format_summary(qpu_budget.load(ROOT))}")
    print(f"\nSummary:  {run_dir / 'summary.json'}")
    try:
        make_plot(run_dir, name, encodings, results)
    except Exception as e:
        print(f"  [!] Plot fehlgeschlagen: {e}")


def make_plot(run_dir, name, encodings, results):
    """Aux-Breaks vs Annealing-Zeit (cell-Linie + edge≡0-Referenz), OHNE Titel."""
    sys.path.insert(0, str(SRC))
    try:
        import theme
        theme.apply()
    except Exception:
        pass
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7, 4.5))
    if "cell" in results and results["cell"].get("sweep"):
        sweep = results["cell"]["sweep"]
        xs = [p["annealing_time_us"] for p in sweep]
        ys = [p["mean_aux_breaks"] for p in sweep]
        n_aux = results["cell"].get("num_aux")
        ax.plot(xs, ys, marker="o", color="#d62728", linewidth=1.8,
                markersize=6, markeredgecolor="black", markeredgewidth=0.5,
                label=f"cell (Rosenberg-Aux, #aux={n_aux})")
    if "edge" in results:
        sweep = results["edge"].get("sweep", [])
        if sweep:
            xs = [p["annealing_time_us"] for p in sweep]
            ax.plot(xs, [0] * len(xs), linestyle="--", color="#1f77b4",
                    linewidth=1.6, marker="s", markersize=5,
                    markerfacecolor="none", markeredgecolor="#1f77b4",
                    label="edge (no aux ≡ 0)")
    ax.set_xscale("log")
    ax.set_xlabel("annealing time [us]")
    ax.set_ylabel("mean aux-breaks per run")
    ax.set_ylim(bottom=0)
    ax.grid(True, which="both", linestyle=":", linewidth=0.6, alpha=0.6)
    ax.legend(frameon=True)
    fig.tight_layout()

    fname = f"anneal_aux_breaks_{name}.png"
    fig.savefig(run_dir / fname, dpi=160, facecolor="white")
    print(f"Plot:     {run_dir / fname}")
    try:
        PICTURES_DIR.mkdir(parents=True, exist_ok=True)
        fig.savefig(PICTURES_DIR / fname, dpi=160, facecolor="white")
        print(f"Plot:     {PICTURES_DIR / fname}")
    except Exception as e:
        print(f"  [!] Kopie in pictures/ fehlgeschlagen: {e}")
    plt.close(fig)


def write_summary(run_dir, name, inst, encodings, anneal_times, num_runs,
                  use_filter, qpu_solver_name, topology, cfgs, results):
    summary = {
        "metadata": {
            "experiment_name": "anneal_aux_sweep",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "solver": "QuantumAnnealing", "anneal_family": "forward standard",
            "library": "dwave-system",
            "library_version": lib_version("dwave-system"),
            "qpu_solver": qpu_solver_name, "qpu_topology": topology,
            "source_module":
                "experiments/cell_vs_edge_qa/anneal_aux_sweep.py",
            "instance": name, "grid": f"{inst.WIDTH}x{inst.HEIGHT}",
            "num_colors": inst.NUM_COLORS, "encodings": encodings,
            "anneal_times_us": anneal_times,
            "metric": ("Rosenberg-Aux-Breaks: y != x_a AND x_b, gezaehlt auf dem "
                       "besten Sample je Run. edge ohne Aux -> ≡0 (kein QPU). "
                       "Identisches Setup wie anneal_time_sweep."),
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
