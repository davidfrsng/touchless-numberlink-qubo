"""Plots fuer phase_transitioning_sa (RQ3 Phase Transition).

Pro Farbzahl liegen MEHRERE Instanzen vor -> jede Kurve zeigt die MITTLERE
Metrik (Linie), das 95%-Konfidenzintervall des Mittelwerts (Bootstrap ueber die
Instanzen, schattiertes Band) UND die Einzelinstanz-Punkte (transparent
gestreut). Bei nur 1 Instanz (z.B. 3 Farben) gibt es kein CI-Band, nur den
Punkt. Funktioniert mit einem oder beiden Encodings im Lauf.

  1) phase_transition_tts.png  - Hauptplot: TTS_99(wall, log-y) vs Farbzahl,
     EINE Kurve je Gittergroesse, je Encoding ein Panel. Mittel + Streuband +
     Einzelpunkte. Das Minimum der Mittelkurve (= optimale Terminal-Paar-Zahl,
     Antwort auf RQ3) ist mit Stern markiert.
  2) phase_transition_panels.png - 2x2: TTS_99 / Erfolgsrate / mittlere
     Wall-Zeit / p_gs(read), je vs Farbzahl, Kurve je Groesse (cell+edge
     ueberlagert per Linienstil).
  3) phase_transition_fillratio.png - TTS_99 vs Terminal-Fuellgrad
     (2*Farben / Zellen): normierte x-Achse.
  4) phase_transition_heatmap.png - Heatmap Gittergroesse x Farbzahl -> mittlere
     TTS_99 (log), je Encoding.

Aufruf:
  python visualize.py [run_dir]
"""
import sys
import json
import math
import random
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

# Aggregation aus analyze.py wiederverwenden (gleiches Paket).
from analyze import build_curve, aggregate_by_color, _finite

ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS = ROOT / "results" / "phase_transitioning_sa"

# feste Farbe je Gittergroesse (konsistent ueber alle Plots)
SIZE_COLORS = {"5x5": "#0072B2", "6x6": "#009E73", "7x7": "#D55E00",
               "8x8": "#CC79A7"}
ENC_STYLE = {"cell": "-", "edge": "--"}
ENC_MARKER = {"cell": "o", "edge": "s"}


def latest_run_dir():
    cands = [p for p in RESULTS.glob("*") if (p / "summary.json").exists()]
    return sorted(cands, key=lambda p: p.name)[-1] if cands else None


def _aggregated(results):
    """{encoding: {size: [aggregierte Records je Farbzahl]}}."""
    out = {}
    for enc, per in results.items():
        by_size = build_curve(per)
        out[enc] = {size: aggregate_by_color(curve)
                    for size, curve in by_size.items()}
    return out


def _ci95_mean(vals, n_boot=2000, seed=0):
    """95%-Konfidenzintervall des MITTELWERTS ueber die Instanzen (Bootstrap,
    verteilungsfrei). Bei n<2 kein CI (None, None)."""
    vals = [v for v in vals if _finite(v)]
    if len(vals) < 2:
        return (None, None)
    rng = random.Random(seed)
    means = sorted(sum(rng.choice(vals) for _ in vals) / len(vals)
                   for _ in range(n_boot))
    return (means[int(0.025 * n_boot)], means[int(0.975 * n_boot)])


def _plot_metric(ax, agg, key, color, marker, style, label, xkey="num_colors"):
    """Mittel-Linie + 95%-CI-Band (Bootstrap ueber Instanzen) + Einzelinstanz-
    Punkte fuer eine Metrik. Gibt (xs, means) der endlichen Mittelwerte zurueck."""
    xs, means, los, his = [], [], [], []
    for r in agg:
        m = r[key]["mean"]
        x = r[xkey]
        rv = [v for v in (d.get(key) for d in r["raw"]) if _finite(v)]
        if rv:
            ax.scatter([x] * len(rv), rv, color=color, s=22, alpha=0.35,
                       edgecolor="none", zorder=2)
        if not _finite(m):
            continue
        xs.append(x)
        means.append(m)
        lo, hi = _ci95_mean(rv)
        los.append(lo if lo is not None else m)
        his.append(hi if hi is not None else m)
    if xs:
        ax.plot(xs, means, style, marker=marker, color=color, label=label,
                linewidth=1.8, markersize=7, markeredgecolor="black",
                markeredgewidth=0.5, zorder=3)
        ax.fill_between(xs, los, his, color=color, alpha=0.18, zorder=1)
    return xs, means


def _unsolved_x(agg, xkey="num_colors"):
    """x-Werte (Farbzahl/Fuellgrad), bei denen KEINE Instanz geloest wurde."""
    return [r[xkey] for r in agg if r["n_solved"] == 0]


# ----------------------------------------------------------------------------
def plot_main_tts(run_dir, aggr):
    encs = list(aggr.keys())
    fig, axes = plt.subplots(1, len(encs), figsize=(6.5 * len(encs), 5.2),
                             squeeze=False)
    for ax, enc in zip(axes[0], encs):
        for size, agg in sorted(aggr[enc].items()):
            col = SIZE_COLORS.get(size, "#444")
            xs, means = _plot_metric(ax, agg, "tts_99_wall", col,
                                     ENC_MARKER.get(enc, "o"), "-", f"{size}")
            if means:
                bi = int(np.argmin(means))
                ax.scatter([xs[bi]], [means[bi]], marker="*", s=320, color=col,
                           edgecolor="black", linewidth=1.0, zorder=5)
                xinf = _unsolved_x(agg)
                if xinf:
                    ytop = max(means) * 3
                    ax.scatter(xinf, [ytop] * len(xinf), marker="x", color=col,
                               s=60, zorder=4)
        ax.set_yscale("log")
        ax.set_xlabel("Terminal-Paare (Farben)")
        ax.set_ylabel("TTS_99 zur Loesung, Wall-Zeit [s]")
        ax.set_title(f"Encoding: {enc}")
        ax.grid(True, which="both", alpha=0.3)
        ax.legend(title="Gittergroesse")
    fig.suptitle("RQ3 Phase Transition - TTS_99 vs Terminal-Paare "
                 "(Linie=Mittel, Band=95%-CI, Punkte=Instanzen, Stern=Optimum)",
                 fontsize=12)
    fig.text(0.5, 0.005, "x = keine Instanz dieser Farbzahl geloest (Erfolg 0)",
             ha="center", fontsize=8, style="italic")
    fig.tight_layout(rect=[0, 0.02, 1, 0.96])
    out = run_dir / "phase_transition_tts.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"Plot: {out}")


def plot_panels(run_dir, aggr):
    panels = [("TTS_99 (wall) [s]", "tts_99_wall", True),
              ("Erfolgsrate", "success_rate", False),
              ("mittlere Wall-Zeit [s]", "mean_wall_seconds", True),
              ("p_gs (read-level)", "p_gs_read", False)]
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    axes = axes.flatten()
    for ax, (title, key, logy) in zip(axes, panels):
        for enc, by_size in aggr.items():
            for size, agg in sorted(by_size.items()):
                _plot_metric(ax, agg, key, SIZE_COLORS.get(size, "#444"),
                             ENC_MARKER.get(enc, "o"), ENC_STYLE.get(enc, "-"),
                             f"{size}/{enc}")
        ax.set_title(title)
        ax.set_xlabel("Terminal-Paare (Farben)")
        if logy:
            ax.set_yscale("log")
        ax.grid(True, which="both", alpha=0.3)
    size_handles = [Line2D([0], [0], color=c, marker="o", label=s)
                    for s, c in SIZE_COLORS.items() if any(s in by for by in aggr.values())]
    enc_handles = [Line2D([0], [0], color="#444", linestyle=ENC_STYLE[e],
                          marker=ENC_MARKER[e], label=e) for e in aggr]
    fig.legend(handles=size_handles + enc_handles, loc="upper center",
               ncol=max(1, len(size_handles) + len(enc_handles)), fontsize=9)
    fig.suptitle("RQ3 Phase Transition - Metriken vs Terminal-Paare "
                 "(Farbe=Groesse, Stil=Encoding; Band=95%-CI)", fontsize=13,
                 y=0.99)
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    out = run_dir / "phase_transition_panels.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"Plot: {out}")


def plot_fillratio(run_dir, aggr):
    """TTS_99 vs Terminal-Fuellgrad (2*Farben/Zellen) - normierte Constraint-
    Dichte."""
    encs = list(aggr.keys())
    fig, axes = plt.subplots(1, len(encs), figsize=(6.5 * len(encs), 5.0),
                             squeeze=False)
    for ax, enc in zip(axes[0], encs):
        for size, agg in sorted(aggr[enc].items()):
            _plot_metric(ax, agg, "tts_99_wall", SIZE_COLORS.get(size, "#444"),
                         ENC_MARKER.get(enc, "o"), "-", size,
                         xkey="terminal_fill_ratio")
        ax.set_yscale("log")
        ax.set_xlabel("Terminal-Fuellgrad  (2*Farben / Zellen)")
        ax.set_ylabel("TTS_99 (wall) [s]")
        ax.set_title(f"Encoding: {enc}")
        ax.grid(True, which="both", alpha=0.3)
        ax.legend(title="Gittergroesse")
    fig.suptitle("RQ3 - TTS_99 vs Constraint-Dichte (normierte x-Achse)",
                 fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    out = run_dir / "phase_transition_fillratio.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"Plot: {out}")


def plot_heatmap(run_dir, aggr):
    encs = list(aggr.keys())
    all_sizes = sorted({s for by in aggr.values() for s in by})
    all_colors = sorted({r["num_colors"] for by in aggr.values()
                         for agg in by.values() for r in agg})
    fig, axes = plt.subplots(1, len(encs), figsize=(6.0 * len(encs), 4.6),
                             squeeze=False)
    for ax, enc in zip(axes[0], encs):
        grid = np.full((len(all_sizes), len(all_colors)), np.nan)
        for si, size in enumerate(all_sizes):
            for r in aggr[enc].get(size, []):
                ci = all_colors.index(r["num_colors"])
                tts = r["tts_99_wall"]["mean"]
                grid[si, ci] = (math.log10(tts) if _finite(tts) and tts > 0
                                else np.nan)
        im = ax.imshow(grid, aspect="auto", cmap="viridis", origin="lower")
        ax.set_xticks(range(len(all_colors)))
        ax.set_xticklabels(all_colors)
        ax.set_yticks(range(len(all_sizes)))
        ax.set_yticklabels(all_sizes)
        ax.set_xlabel("Terminal-Paare (Farben)")
        ax.set_ylabel("Gittergroesse")
        ax.set_title(f"Encoding: {enc}")
        for si in range(len(all_sizes)):
            row = grid[si]
            if np.any(~np.isnan(row)):
                ci = int(np.nanargmin(row))
                ax.scatter([ci], [si], marker="*", s=220, color="white",
                           edgecolor="black", linewidth=0.8)
        gmean = np.nanmean(grid) if np.any(~np.isnan(grid)) else 0.0
        for si in range(len(all_sizes)):
            for ci in range(len(all_colors)):
                if not np.isnan(grid[si, ci]):
                    ax.text(ci, si, f"{10**grid[si,ci]:.2g}", ha="center",
                            va="center", fontsize=7,
                            color="white" if grid[si, ci] > gmean else "black")
        fig.colorbar(im, ax=ax, label="log10 mittlere TTS_99 (wall) [s]")
    fig.suptitle("RQ3 - mittlere TTS_99-Heatmap (Stern = Optimum je Groesse)",
                 fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    out = run_dir / "phase_transition_heatmap.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"Plot: {out}")


def visualize(run_dir):
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    aggr = _aggregated(summary["results"])
    plot_main_tts(run_dir, aggr)
    plot_panels(run_dir, aggr)
    plot_fillratio(run_dir, aggr)
    plot_heatmap(run_dir, aggr)


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_run_dir()
    if run_dir is None or not (run_dir / "summary.json").exists():
        print("[X] keine summary.json. Aufruf: python visualize.py [run_dir]")
        sys.exit(1)
    visualize(run_dir)


if __name__ == "__main__":
    main()
