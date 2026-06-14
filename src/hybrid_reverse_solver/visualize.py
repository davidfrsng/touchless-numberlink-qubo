"""Best-Practice-Visualisierung fuer hybrid_reverse_solver.

Liest die summary.json eines Laufs und zeichnet die Methoden (qa vs hybrid) als
gruppierte Balken ueber die nach Haerte sortierten Instanzen - ein Multi-Panel-
Ueberblick der wichtigsten Benchmark-Metriken plus ein eigenes Panel fuer den
SA->RA-Uplift (Verstoss-Reduktion durch Reverse Annealing gegenueber der SA-
Startloesung). Speichert hybrid_vs_qa_overview.png in den Lauf-Ordner.

Aufruf:
  python visualize.py [run_dir]   # ohne Argument: neuester Lauf unter
                                  # results/hybrid_reverse_solver/
"""
import sys
import json
import math
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _logy_regression(ax, xs, ys, color):
    """Lineare Regression in (x, log10(y)) - auf log-y eine Gerade = exponentielles
    Wachstum TTS ~ 10^(a*x). Zeichnet die Fit-Linie, gibt (slope, r2) zurueck."""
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

ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS = ROOT / "results" / "hybrid_reverse_solver"

METHOD_COLOR = {"qa": "#0072B2", "hybrid": "#D55E00"}
METHODS = ["qa", "hybrid"]

# (titel, pfad, log-y?). Ein Panel pro Eintrag (ausser dem Uplift-Panel).
PANELS = [
    ("Erfolgsrate", ("aggregate", "success_rate"), False),
    ("Approximation-Ratio (best)", ("aggregate", "approximation_ratio_best"), False),
    ("p_gs (read-level)", ("aggregate", "ground_state_probability_read_level"), False),
    ("Energie-Gap zum Minimum", ("aggregate", "energy_gap_to_min"), False),
    ("Chain-Break (max, mittel)", ("aggregate", "mean_chain_break_fraction_max"), False),
    ("mittlere QPU-Zeit [s]", ("aggregate", "mean_qpu_seconds"), False),
    ("TTS_99 QPU [s]", ("aggregate", "tts_99_to_solution_qpu_seconds"), True),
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
    order = summary["instances_sorted_by_hardness"]
    n = len(order)
    x = list(range(n))
    width = 0.8 / len(METHODS)

    n_panels = len(PANELS) + 1  # + Uplift-Panel
    ncols = 2
    nrows = (n_panels + ncols - 1) // ncols
    fig, axes = plt.subplots(nrows, ncols, figsize=(7 * ncols, 3.2 * nrows))
    axes = axes.flatten()

    for ax, (title, path, logy) in zip(axes, PANELS):
        for j, m in enumerate(METHODS):
            vals, missing = [], []
            for name in order:
                v = _dig(results.get(name, {}).get(m, {}), path)
                vals.append(0.0 if v is None else float(v))
                missing.append(v is None)
            offs = [xi + (j - (len(METHODS) - 1) / 2) * width for xi in x]
            bars = ax.bar(offs, vals, width, label=m, color=METHOD_COLOR.get(m),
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

    # SA->RA-Uplift-Panel: Verstoss-Reduktion (seed -> RA-best), Rescues markiert.
    ax = axes[len(PANELS)]
    deltas, rescued = [], []
    for name in order:
        up = _dig(results.get(name, {}).get("hybrid", {}), ("sa_to_ra_uplift",))
        deltas.append(float(up.get("delta_violations_best") or 0.0) if up else 0.0)
        rescued.append(bool(up and up.get("rescued_invalid_to_valid")))
    bars = ax.bar(x, deltas, 0.7, color="#009E73", edgecolor="black",
                  linewidth=0.4)
    for b, rc in zip(bars, rescued):
        if rc:
            b.set_color("#CC79A7")  # invalid->valid gerettet
    ax.axhline(0, color="black", linewidth=0.6)
    ax.set_title("SA->RA-Uplift: Verstoss-Reduktion (seed - RA-best)\n"
                 "pink = invalid->valid gerettet", fontsize=10)
    ax.set_xticks(x)
    ax.set_xticklabels(order, rotation=45, ha="right", fontsize=8)
    ax.grid(axis="y", alpha=0.3)

    for ax in axes[n_panels:]:
        ax.axis("off")

    s = summary["metadata"].get("reverse_schedule", {})
    fig.suptitle(
        f"hybrid (SA+reverse, s_target={s.get('s_target')}) vs qa (forward)  "
        f"[{summary['metadata'].get('encoding')}, {run_dir.name}]", fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.97])
    out = run_dir / "hybrid_vs_qa_overview.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"Plot: {out}")
    return out


def plot_tts_vs_deficit(run_dir):
    """Scatter TTS_99(QPU) ueber dem SA-Seed-Defizit (seed_residual, die Haerte-
    Achse fuer hybrid-vs-qa); qa und hybrid als zwei farbige Serien im selben
    Plot. Pro Instanz teilen sich beide Serien dieselbe x-Position (das Defizit
    ist instanz-, nicht methodenspezifisch). Instanzen ohne loesbaren TTS
    (Erfolg 0 -> TTS=inf) werden ausgelassen."""
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    results = summary["results"]
    order = summary["instances_sorted_by_hardness"]
    enc = summary["metadata"].get("encoding")

    fig, ax = plt.subplots(figsize=(8.5, 5.5))
    omitted = 0
    for m in METHODS:
        xs, ys = [], []
        for name in order:
            up = _dig(results.get(name, {}).get("hybrid", {}),
                      ("sa_to_ra_uplift",))
            x = up.get("seed_residual") if up else None
            y = _dig(results.get(name, {}).get(m, {}),
                     ("aggregate", "tts_99_to_solution_qpu_seconds"))
            if x is None or y is None or not math.isfinite(y) or y <= 0:
                omitted += (y is not None and x is not None)
                continue
            xs.append(x)
            ys.append(y)
        color = METHOD_COLOR.get(m)
        slope, r2 = _logy_regression(ax, xs, ys, color)
        lbl = m if slope is None else f"{m} (Fit R²={r2:.2f})"
        ax.scatter(xs, ys, label=lbl, color=color,
                   edgecolor="black", linewidth=0.5, s=55, alpha=0.85)
    ax.set_xlabel("SA-Seed-Defizit  seed_residual = (E_seed - theo_min)/|theo_min|"
                  "  (edge: rohe Seed-Energie)")
    ax.set_ylabel("TTS_99 zur Loesung, QPU [s]")
    ax.set_yscale("log")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(title="Methode")
    ax.set_title(f"TTS_99 (QPU) vs SA-Seed-Defizit - qa vs hybrid  "
                 f"[{enc}, {run_dir.name}]"
                 + (f"\n({omitted} Punkte mit Erfolg=0/TTS=inf ausgelassen)"
                    if omitted else ""))
    out = run_dir / "hybrid_vs_qa_tts_vs_deficit.png"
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
    plot_tts_vs_deficit(run_dir)


if __name__ == "__main__":
    main()
