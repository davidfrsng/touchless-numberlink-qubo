"""Best-Practice-Visualisierung fuer sa_vs_sqa.

Zeichnet die Solver (sa vs sqa) als gruppierte Balken ueber die nach Haerte
(max_chain) sortierten Flow-Free-Instanzen plus die Weak-Strong-Cluster-
Positivkontrolle - ein Multi-Panel-Ueberblick der wichtigsten Metriken. Der
Schluessel-Plot ist die Positivkontrolle (p_gs SQA vs SA): zeigt SQA >> SA auf
der hohen schmalen Barriere und damit, dass der SQA-Sampler Tunneln wirklich
abbildet, waehrend auf Flow-Free sqa ~ sa bleibt (kein Tunnelvorteil).

Speichert sa_vs_sqa_overview.png + sa_vs_sqa_pgs_vs_maxchain.png.

Aufruf:
  python visualize.py [run_dir]   # ohne Argument: neuester Lauf unter
                                  # results/sa_vs_sqa/
"""
import sys
import json
import math
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS = ROOT / "results" / "sa_vs_sqa"

SOLVER_COLOR = {"sa": "#009E73", "sqa": "#0072B2"}
SOLVERS = ["sa", "sqa"]

PANELS = [
    ("Erfolgsrate", ("aggregate", "success_rate"), False),
    ("p_gs (read-level)", ("aggregate", "ground_state_probability_read_level"), False),
    ("Approximation-Ratio (best)", ("aggregate", "approximation_ratio_best"), False),
    ("Residual-Energie (normiert)", ("aggregate", "residual_energy_normalized"), False),
    ("Energie-Gap zum Minimum", ("aggregate", "energy_gap_to_min"), False),
    ("mittlere Wall-Zeit [s]", ("aggregate", "mean_wall_seconds"), True),
]


def _dig(block, path):
    cur = block
    for k in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    return cur


def latest_run_dir():
    cands = [p for p in RESULTS.glob("*") if (p / "summary.json").exists()]
    return sorted(cands, key=lambda p: p.name)[-1] if cands else None


def visualize(run_dir):
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    results = summary["results"]
    order = list(summary["instances_sorted_by_hardness"])
    if "WSC_control" in results:
        order = order + ["WSC_control"]          # Kontrolle als letzte Saeule
    enc = summary["metadata"].get("encoding")
    n = len(order)
    x = list(range(n))
    width = 0.8 / len(SOLVERS)

    ncols = 2
    nrows = (len(PANELS) + ncols - 1) // ncols
    fig, axes = plt.subplots(nrows, ncols, figsize=(7 * ncols, 3.2 * nrows))
    axes = axes.flatten()

    for ax, (title, path, logy) in zip(axes, PANELS):
        for j, s in enumerate(SOLVERS):
            vals, missing = [], []
            for name in order:
                v = _dig(results.get(name, {}).get(s, {}), path)
                vals.append(0.0 if v is None else float(v))
                missing.append(v is None)
            offs = [xi + (j - (len(SOLVERS) - 1) / 2) * width for xi in x]
            bars = ax.bar(offs, vals, width, label=s, color=SOLVER_COLOR.get(s),
                          edgecolor="black", linewidth=0.4)
            for b, miss in zip(bars, missing):
                if miss:
                    b.set_hatch("//")
                    b.set_alpha(0.35)
        ax.set_title(title, fontsize=11)
        ax.set_xticks(x)
        ax.set_xticklabels(order, rotation=45, ha="right", fontsize=8)
        ax.grid(axis="y", alpha=0.3)
        if logy:
            ax.set_yscale("log")
        ax.legend(fontsize=8)
        # WSC-Kontrolle visuell abtrennen
        if "WSC_control" in order:
            ax.axvline(n - 1.5, color="grey", linestyle=":", linewidth=1)

    for ax in axes[len(PANELS):]:
        ax.axis("off")

    fig.suptitle(f"sa (thermisch) vs sqa (Tunneln)  [{enc}, {run_dir.name}]  "
                 f"- letzte Saeule = WSC-Positivkontrolle", fontsize=12)
    fig.tight_layout(rect=[0, 0, 1, 0.97])
    out = run_dir / "sa_vs_sqa_overview.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"Plot: {out}")
    return out


def plot_pgs_vs_maxchain(run_dir):
    """Scatter read-level p_gs ueber der Haerte-Achse max_chain, sa und sqa als
    zwei Serien. Kernaussage: die Punktwolken liegen aufeinander (sqa ~ sa ->
    kein Tunnelvorteil auf Flow-Free). Die WSC-Kontrolle (kein max_chain) wird
    separat als Balkenpaar p_gs rechts angesetzt."""
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    results = summary["results"]
    order = summary["instances_sorted_by_hardness"]
    enc = summary["metadata"].get("encoding")

    fig, (ax, axc) = plt.subplots(
        1, 2, figsize=(11, 5), gridspec_kw={"width_ratios": [3, 1]})
    for s in SOLVERS:
        xs, ys = [], []
        for name in order:
            per = results.get(name, {})
            mc = _dig(per, ("instance", "max_chain"))
            y = _dig(per.get(s, {}),
                     ("aggregate", "ground_state_probability_read_level"))
            if mc is None or y is None or not math.isfinite(y):
                continue
            xs.append(mc + (0.12 if s == "sqa" else -0.12))   # Jitter (Darstellung)
            ys.append(y)
        ax.scatter(xs, ys, label=s, color=SOLVER_COLOR.get(s),
                   edgecolor="black", linewidth=0.5, s=55, alpha=0.85)
    ax.set_xlabel("max. Kettenlaenge des Embeddings (Haerte-Proxy)")
    ax.set_ylabel("p_gs (read-level)")
    ax.grid(True, alpha=0.3)
    ax.legend(title="Solver")
    ax.set_title(f"p_gs vs max_chain - sa vs sqa  [{enc}]\n"
                 "Flow-Free: sqa ~ sa (kein Tunnelvorteil)")

    # WSC-Positivkontrolle als Balkenpaar
    ctl = results.get("WSC_control", {})
    p_sa = _dig(ctl.get("sa", {}),
                ("aggregate", "ground_state_probability_read_level"))
    p_sqa = _dig(ctl.get("sqa", {}),
                 ("aggregate", "ground_state_probability_read_level"))
    if p_sa is not None and p_sqa is not None:
        axc.bar([0, 1], [p_sa, p_sqa],
                color=[SOLVER_COLOR["sa"], SOLVER_COLOR["sqa"]],
                edgecolor="black")
        axc.set_xticks([0, 1])
        axc.set_xticklabels(["sa", "sqa"])
        axc.set_ylabel("p_gs (read-level)")
        axc.set_title("WSC-Positivkontrolle\n(erwartet sqa >> sa)")
        axc.grid(axis="y", alpha=0.3)
    else:
        axc.axis("off")

    out = run_dir / "sa_vs_sqa_pgs_vs_maxchain.png"
    fig.tight_layout()
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"Plot: {out}")
    return out


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_run_dir()
    if run_dir is None or not (run_dir / "summary.json").exists():
        print("[X] keine summary.json. Aufruf: python visualize.py [run_dir]")
        sys.exit(1)
    visualize(run_dir)
    plot_pgs_vs_maxchain(run_dir)


if __name__ == "__main__":
    main()
