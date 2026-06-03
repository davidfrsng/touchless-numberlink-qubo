"""Visualisierung eines sa_solver-Laufs.

Liest pro Run-Verzeichnis die beiden vom sa_solver/run.py erzeugten
Dateien:

  - summary.json   (metadata, instance, qubo, hyperparameters, per_run, ...)
  - analysis.json  (energy, wall_time_seconds, success, violations, ...)

und rendert die wichtigsten Statistiken als Multi-Panel-Plot:

  1. Energie-Histogramm (mit Mittelwert + Ground-State-Linie)
  2. Wall-Zeit-Histogramm (mit Mittelwert + 95%-CI-Band)
  3. Violation-Kategorien (Bar-Chart)
  4. Kennzahlen-Tafel (Erfolgsrate, P_GS, TTS_99, Optimalitätslücke)

Aufruf:
  python src/sa/sa_visualizer.py [run_dir | summary.json | results/sa_solver]

  Ohne Argument: nimmt den jüngsten Run unter
                 flowfree-qubo/results/sa_solver/.
"""
import sys
import json
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_RESULTS = ROOT / "results" / "sa_solver"


def find_latest_run(base):
    base = Path(base)
    candidates = sorted(base.rglob("summary.json"),
                        key=lambda p: p.stat().st_mtime, reverse=True)
    if not candidates:
        raise FileNotFoundError(
            f"Keine summary.json unter {base} gefunden.")
    return candidates[0].parent


def resolve_run_dir(arg):
    if arg is None:
        return find_latest_run(DEFAULT_RESULTS)
    p = Path(arg)
    if p.is_file():
        return p.parent
    if p.is_dir():
        if (p / "summary.json").exists():
            return p
        return find_latest_run(p)
    raise FileNotFoundError(f"Pfad existiert nicht: {arg}")


def load_run(run_dir):
    run_dir = Path(run_dir)
    summary_path = run_dir / "summary.json"
    analysis_path = run_dir / "analysis.json"
    if not summary_path.exists():
        raise FileNotFoundError(f"summary.json fehlt in {run_dir}")
    if not analysis_path.exists():
        raise FileNotFoundError(
            f"analysis.json fehlt in {run_dir} "
            "(von run.py via analyze_runs erzeugt).")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    return summary, analysis


def _format_optional(x, fmt=".2f"):
    if x is None:
        return "n/a"
    return format(x, fmt)


def visualize(run_dir, out_path=None, show=True):
    run_dir = Path(run_dir)
    summary, analysis = load_run(run_dir)

    meta = summary["metadata"]
    inst = summary["instance"]
    qubo = summary["qubo"]
    hp = summary["hyperparameters"]
    per_run = summary["per_run"]
    agg = summary["aggregate"]

    en = analysis["energy"]
    wt = analysis["wall_time_seconds"]
    succ = analysis["success"]
    viol = analysis["violations"]

    energies = np.array(en["all_energies"], dtype=float)
    times = np.array([r["wall_seconds"] for r in per_run], dtype=float)
    best_e = en["best"]
    mean_e = en["mean"]
    mean_t = wt["wall_seconds_mean"]
    ci_t = wt.get("wall_seconds_ci95_mean")
    p_gs = succ["ground_state_probability"]
    success = succ["success_rate"]
    valid_runs = succ["valid_runs"]

    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    fig.suptitle(
        f"{meta['experiment_name']}  —  "
        f"{inst['grid_width']}x{inst['grid_height']} / "
        f"{inst['num_colors']} Farben  —  "
        f"{hp['num_runs']} Runs",
        fontsize=13, fontweight="bold")

    # === (1) Energie-Histogramm ===
    ax = axes[0][0]
    bins = max(8, min(30, len(energies) // 2))
    ax.hist(energies, bins=bins, color="#4287F5",
            edgecolor="black", alpha=0.85)
    ax.axvline(best_e, color="#27AE60", lw=2,
               label=f"Best (Ground State) = {best_e:.2f}")
    ax.axvline(mean_e, color="#E74C3C", lw=2, ls="--",
               label=f"Mean = {mean_e:.2f}")
    ax.set_xlabel("Energie")
    ax.set_ylabel("Anzahl Runs")
    ax.set_title("Energie-Verteilung")
    ax.legend(fontsize=9)
    ax.grid(alpha=0.3)

    # === (2) Wall-Zeit-Histogramm ===
    ax = axes[0][1]
    ax.hist(times, bins=bins, color="#A142F5",
            edgecolor="black", alpha=0.85)
    ax.axvline(mean_t, color="#E74C3C", lw=2, ls="--",
               label=f"Mean = {mean_t:.2f}s")
    if ci_t is not None:
        ax.axvspan(ci_t[0], ci_t[1], color="#E74C3C", alpha=0.15,
                   label=f"95%-CI = [{ci_t[0]:.2f}, {ci_t[1]:.2f}]")
    ax.set_xlabel("Wall-Zeit pro Run [s]")
    ax.set_ylabel("Anzahl Runs")
    ax.set_title("Wall-Zeit-Verteilung")
    ax.legend(fontsize=9)
    ax.grid(alpha=0.3)

    # === (3) Violation-Kategorien ===
    ax = axes[1][0]
    rwc = viol["runs_with_category"]
    cats = ["coverage", "degree", "cycle", "endpoint"]
    counts = [rwc.get(k, 0) for k in cats]
    colors = ["#F54242", "#F5A442", "#A142F5", "#42B6F5"]
    bars = ax.bar(cats, counts, color=colors, edgecolor="black", alpha=0.85)
    for b, c in zip(bars, counts):
        ax.text(b.get_x() + b.get_width()/2, b.get_height() + 0.05,
                str(c), ha="center", va="bottom", fontsize=10)
    ax.set_ylabel("Runs mit dieser Verletzung")
    ax.set_title(
        f"Constraint-Verletzungen ({viol['mean_violations_per_run']:.2f} "
        f"Verstöße/Run im Mittel)")
    ax.set_ylim(0, max(counts + [1]) * 1.2)
    ax.grid(alpha=0.3, axis="y")

    # === (4) Kennzahlen-Tafel ===
    ax = axes[1][1]
    ax.axis("off")
    gap_mean = en["optimality_gap_mean"]
    tts99 = succ.get("tts_99_wall_seconds")
    ci_e = en.get("ci95_mean")
    lines = [
        ("Erfolgsrate (valid)", f"{success*100:.1f}%  "
                                f"({valid_runs}/{hp['num_runs']})"),
        ("Ground-State P_GS",   f"{p_gs*100:.1f}%"),
        ("Mean Energie",        f"{mean_e:.2f}  (Std {en['std']:.2f})"),
        ("95%-CI Mean Energie", (f"[{ci_e[0]:.2f}, {ci_e[1]:.2f}]"
                                 if ci_e else "n/a")),
        ("Median / Worst E",    f"{en['median']:.2f} / "
                                f"{en['worst']:.2f}"),
        ("Optim.-Gap (Mean)",   f"{gap_mean:.2f}"),
        ("Mean Wall",           f"{mean_t:.2f}s"),
        ("TTS bei 99% Konf.",   f"{_format_optional(tts99)}s"),
        ("Total Experiment",    f"{agg['total_wall_seconds']:.1f}s"),
        ("QUBO-Variablen",      f"{qubo['num_total_variables']} "
                                f"(Cell {qubo['num_logical_variables']} + "
                                f"Aux {qubo['num_aux_variables']})"),
        ("QUBO-Dichte",         f"{qubo['qubo_density']*100:.1f}%"),
        ("Penalty A/B/M",       f"{hp['A']}/{hp['B']}/{hp['M']}"),
        ("Reads × Sweeps",      f"{hp['num_reads']} × {hp['num_sweeps']}"),
        ("Seed (Start)",        f"{hp['seed_base']}"),
    ]
    y = 0.96
    for label, value in lines:
        ax.text(0.02, y, f"{label}:", fontsize=10, fontweight="bold",
                transform=ax.transAxes, va="top")
        ax.text(0.48, y, value, fontsize=10,
                transform=ax.transAxes, va="top", family="monospace")
        y -= 0.07
    ax.set_title("Kennzahlen")

    plt.tight_layout(rect=(0, 0, 1, 0.96))

    if out_path is None:
        out_path = run_dir / "summary_overview.png"
    plt.savefig(out_path, dpi=130, bbox_inches="tight")
    if show:
        plt.show()
    plt.close(fig)
    return out_path


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    run_dir = resolve_run_dir(arg)
    print(f"Visualisiere: {run_dir}")
    out = visualize(run_dir, show=False)
    print(f"Gespeichert: {out}")


if __name__ == "__main__":
    main()
