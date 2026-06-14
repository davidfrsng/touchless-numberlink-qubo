"""Best-Practice-Visualisierung fuer sa_vs_qa.

Liest die summary.json eines Laufs und zeichnet die Solver (sa vs qa) als
gruppierte Balken ueber die nach Haerte (max_chain) sortierten Instanzen - ein
Multi-Panel-Ueberblick der wichtigsten Benchmark-Metriken. Zusaetzlich der
Schluessel-Plot des Experiments: TTS_99 (wall) ueber der QA-Haerte-Achse
max_chain, sa und qa als zwei Serien mit log-linearer Regression - zeigt, ob QA
mit der Embedding-Groesse abfaellt, waehrend SA flach bleibt.

Speichert sa_vs_qa_overview.png + sa_vs_qa_tts_vs_maxchain.png in den Lauf-Ordner.

Aufruf:
  python visualize.py [run_dir]   # ohne Argument: neuester Lauf unter
                                  # results/sa_vs_qa/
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
RESULTS = ROOT / "results" / "sa_vs_qa"

SOLVER_COLOR = {"sa": "#009E73", "qa": "#0072B2"}
SOLVERS = ["sa", "qa"]

# (titel, pfad, log-y?). Ein Panel pro Eintrag.
PANELS = [
    ("Erfolgsrate", ("aggregate", "success_rate"), False),
    ("Approximation-Ratio (best)", ("aggregate", "approximation_ratio_best"), False),
    ("p_gs (read-level)", ("aggregate", "ground_state_probability_read_level"), False),
    ("Energie-Gap zum Minimum", ("aggregate", "energy_gap_to_min"), False),
    ("Residual-Energie (normiert)", ("aggregate", "residual_energy_normalized"), False),
    ("mittlere Wall-Zeit [s]", ("aggregate", "mean_wall_seconds"), True),
    ("TTS_99 (wall) [s]", ("aggregate", "tts_99_to_solution_wall_seconds"), True),
]


def _dig(block, path):
    cur = block
    for k in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    return cur


def _logy_regression(ax, xs, ys, color):
    """Lineare Regression in (x, log10(y)) - auf log-y eine Gerade =
    exponentielles Wachstum y ~ 10^(a*x). Zeichnet die Fit-Linie, gibt
    (slope, r2)."""
    if len(xs) < 2 or len(set(xs)) < 2:
        return None, None
    lx = np.asarray(xs, float)
    ly = np.log10(np.asarray(ys, float))
    slope, intercept = np.polyfit(lx, ly, 1)
    pred = slope * lx + intercept
    ss_res = float(np.sum((ly - pred) ** 2))
    ss_tot = float(np.sum((ly - ly.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    xline = np.linspace(lx.min(), lx.max(), 100)
    ax.plot(xline, 10 ** (slope * xline + intercept), "--", color=color,
            linewidth=1.6, alpha=0.9)
    return slope, r2


def latest_run_dir():
    cands = [p for p in RESULTS.glob("*") if (p / "summary.json").exists()]
    return sorted(cands, key=lambda p: p.name)[-1] if cands else None


def _instance_max_chain(per):
    """encoding-spezifische max_chain der Instanz (aus dem QA-Embedding)."""
    return _dig(per.get("qa", {}), ("embedding", "max_chain_length"))


def visualize(run_dir):
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    results = summary["results"]
    order = summary["instances_sorted_by_hardness"]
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

    for ax in axes[len(PANELS):]:
        ax.axis("off")

    fig.suptitle(f"sa (CPU) vs qa (forward QPU)  [{enc}, {run_dir.name}]",
                 fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.97])
    out = run_dir / "sa_vs_qa_overview.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"Plot: {out}")
    return out


def plot_tts_vs_maxchain(run_dir):
    """Scatter TTS_99(wall) ueber der QA-Haerte-Achse max_chain (encoding-
    spezifisch, instanz-, nicht solverspezifisch -> beide Serien teilen die
    x-Position). sa und qa als zwei Serien mit log-linearer Regression.
    Kernaussage: QA waechst mit max_chain, SA bleibt flach. Instanzen ohne
    loesbaren TTS (Erfolg 0 -> TTS=inf) oder ohne max_chain (QA nicht embeddbar)
    werden ausgelassen."""
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    results = summary["results"]
    order = summary["instances_sorted_by_hardness"]
    enc = summary["metadata"].get("encoding")

    fig, ax = plt.subplots(figsize=(8.5, 5.5))
    omitted = 0
    for s in SOLVERS:
        xs, ys = [], []
        for name in order:
            per = results.get(name, {})
            mc = _instance_max_chain(per)
            y = _dig(per.get(s, {}),
                     ("aggregate", "tts_99_to_solution_wall_seconds"))
            if mc is None or y is None or not math.isfinite(y) or y <= 0:
                omitted += (mc is not None and y is not None)
                continue
            xs.append(mc)
            ys.append(y)
        color = SOLVER_COLOR.get(s)
        slope, r2 = _logy_regression(ax, xs, ys, color)
        lbl = s if slope is None else f"{s} (Fit R²={r2:.2f})"
        ax.scatter(xs, ys, label=lbl, color=color, edgecolor="black",
                   linewidth=0.5, s=55, alpha=0.85)
    ax.set_xlabel("max. Kettenlaenge des QA-Embeddings (encoding-spezifische "
                  "QA-Haerte)")
    ax.set_ylabel("TTS_99 zur Loesung, Wall-Zeit [s]")
    ax.set_yscale("log")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(title="Solver")
    ax.set_title(f"TTS_99 (wall) vs max_chain - sa vs qa  [{enc}, {run_dir.name}]"
                 + (f"\n({omitted} Punkte mit Erfolg=0/TTS=inf ausgelassen)"
                    if omitted else ""))
    out = run_dir / "sa_vs_qa_tts_vs_maxchain.png"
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
    plot_tts_vs_maxchain(run_dir)


if __name__ == "__main__":
    main()
