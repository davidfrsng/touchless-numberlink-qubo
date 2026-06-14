"""Plots fuer phase_transitioning_sa (RQ3 Phase Transition).

Erzeugt aussagekraeftige Visualisierungen der Phasenuebergangs-Kurven
TTS_99 vs Terminal-Paare (Farben) je Gittergroesse:

  1) phase_transition_tts.png  - Hauptplot: TTS_99(wall, log-y) vs Farbzahl,
     EINE Kurve je Gittergroesse, je Encoding ein Panel. Das Minimum jeder
     Kurve (= optimale Terminal-Paar-Zahl, Antwort auf RQ3) ist mit Stern
     markiert.
  2) phase_transition_panels.png - 2x2: TTS_99 / Erfolgsrate / mittlere
     Wall-Zeit / Variablen, je vs Farbzahl, Kurve je Groesse (cell+edge
     ueberlagert per Linienstil).
  3) phase_transition_fillratio.png - TTS_99 vs Terminal-Fuellgrad
     (2*Farben / Zellen): normierte x-Achse, ueber die sich Gittergroessen
     ueberlagern -> zeigt, ob der Phasenuebergang bei einem gemeinsamen
     Constraint-Dichte-Wert liegt.
  4) phase_transition_heatmap.png - Heatmap Gittergroesse x Farbzahl -> TTS_99
     (log), je Encoding.

Aufruf:
  python visualize.py [run_dir]
"""
import sys
import json
import math
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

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


def _curves(results):
    """{encoding: {size: [(num_colors, blk), ...sortiert]}}."""
    out = {}
    for enc, per in results.items():
        by_size = {}
        for name, blk in per.items():
            by_size.setdefault(blk["instance"]["grid_size"], []).append(blk)
        for size in by_size:
            by_size[size].sort(key=lambda b: b["instance"]["num_colors"])
        out[enc] = by_size
    return out


def _agg(blk, key):
    return blk["aggregate"].get(key)


def _finite(v):
    return v is not None and isinstance(v, (int, float)) and math.isfinite(v)


# ----------------------------------------------------------------------------
def plot_main_tts(run_dir, results):
    curves = _curves(results)
    encs = list(curves.keys())
    fig, axes = plt.subplots(1, len(encs), figsize=(6.5 * len(encs), 5.2),
                             squeeze=False)
    for ax, enc in zip(axes[0], encs):
        for size, blks in sorted(curves[enc].items()):
            xs = [b["instance"]["num_colors"] for b in blks]
            ys = [_agg(b, "tts_99_to_solution_wall_seconds") for b in blks]
            xf = [x for x, y in zip(xs, ys) if _finite(y)]
            yf = [y for y in ys if _finite(y)]
            col = SIZE_COLORS.get(size, "#444")
            ax.plot(xf, yf, ENC_MARKER.get(enc, "o") + "-", color=col,
                    label=f"{size}", linewidth=1.8, markersize=7,
                    markeredgecolor="black", markeredgewidth=0.5)
            # Optimum markieren (min TTS)
            if yf:
                bi = int(np.argmin(yf))
                ax.scatter([xf[bi]], [yf[bi]], marker="*", s=320, color=col,
                           edgecolor="black", linewidth=1.0, zorder=5)
            # Instanzen ohne loesbare TTS (inf) als offene Marker am oberen Rand
            xinf = [x for x, y in zip(xs, ys) if not _finite(y)]
            if xinf and yf:
                ytop = max(yf) * 3
                ax.scatter(xinf, [ytop] * len(xinf), marker="x", color=col,
                           s=60, zorder=4)
        ax.set_yscale("log")
        ax.set_xlabel("Terminal-Paare (Farben)")
        ax.set_ylabel("TTS_99 zur Loesung, Wall-Zeit [s]")
        ax.set_title(f"Encoding: {enc}")
        ax.grid(True, which="both", alpha=0.3)
        ax.legend(title="Gittergroesse")
    fig.suptitle("RQ3 Phase Transition - TTS_99 vs Terminal-Paare je "
                 "Gittergroesse (Stern = Optimum)", fontsize=13)
    fig.text(0.5, 0.005, "x = keine loesbare TTS (Erfolg 0)", ha="center",
             fontsize=8, style="italic")
    fig.tight_layout(rect=[0, 0.02, 1, 0.96])
    out = run_dir / "phase_transition_tts.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"Plot: {out}")


def plot_panels(run_dir, results):
    curves = _curves(results)
    panels = [("TTS_99 (wall) [s]", "tts_99_to_solution_wall_seconds", True),
              ("Erfolgsrate", "success_rate", False),
              ("mittlere Wall-Zeit [s]", "mean_wall_seconds", True),
              ("p_gs (read-level)", "ground_state_probability_read_level", False)]
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    axes = axes.flatten()
    for ax, (title, key, logy) in zip(axes, panels):
        for enc, by_size in curves.items():
            for size, blks in sorted(by_size.items()):
                xs = [b["instance"]["num_colors"] for b in blks]
                ys = [_agg(b, key) for b in blks]
                xf = [x for x, y in zip(xs, ys) if _finite(y)]
                yf = [y for y in ys if _finite(y)]
                if not xf:
                    continue
                ax.plot(xf, yf, ENC_STYLE.get(enc, "-"),
                        marker=ENC_MARKER.get(enc, "o"),
                        color=SIZE_COLORS.get(size, "#444"), linewidth=1.5,
                        markersize=6, markeredgecolor="black",
                        markeredgewidth=0.4, alpha=0.9)
        ax.set_title(title)
        ax.set_xlabel("Terminal-Paare (Farben)")
        if logy:
            ax.set_yscale("log")
        ax.grid(True, which="both", alpha=0.3)
    # gemeinsame Legende (Groesse=Farbe, Encoding=Linienstil)
    size_handles = [Line2D([0], [0], color=c, marker="o", label=s)
                    for s, c in SIZE_COLORS.items()]
    enc_handles = [Line2D([0], [0], color="#444", linestyle=ENC_STYLE[e],
                          marker=ENC_MARKER[e], label=e) for e in curves]
    fig.legend(handles=size_handles + enc_handles, loc="upper center",
               ncol=len(SIZE_COLORS) + len(curves), fontsize=9)
    fig.suptitle("RQ3 Phase Transition - Metriken vs Terminal-Paare "
                 "(Farbe=Groesse, Stil=Encoding)", fontsize=13, y=0.99)
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    out = run_dir / "phase_transition_panels.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"Plot: {out}")


def plot_fillratio(run_dir, results):
    """TTS_99 vs Terminal-Fuellgrad (2*Farben/Zellen) - normierte Constraint-
    Dichte, ueber die sich die Gittergroessen ueberlagern."""
    curves = _curves(results)
    encs = list(curves.keys())
    fig, axes = plt.subplots(1, len(encs), figsize=(6.5 * len(encs), 5.0),
                             squeeze=False)
    for ax, enc in zip(axes[0], encs):
        for size, blks in sorted(curves[enc].items()):
            xs = [b["instance"]["terminal_fill_ratio"] for b in blks]
            ys = [_agg(b, "tts_99_to_solution_wall_seconds") for b in blks]
            xf = [x for x, y in zip(xs, ys) if _finite(y)]
            yf = [y for y in ys if _finite(y)]
            ax.plot(xf, yf, ENC_MARKER.get(enc, "o") + "-",
                    color=SIZE_COLORS.get(size, "#444"), label=size,
                    linewidth=1.6, markersize=6, markeredgecolor="black",
                    markeredgewidth=0.4)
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


def plot_heatmap(run_dir, results):
    curves = _curves(results)
    encs = list(curves.keys())
    all_sizes = sorted({s for by in curves.values() for s in by})
    all_colors = sorted({b["instance"]["num_colors"]
                         for by in curves.values() for bl in by.values()
                         for b in bl})
    fig, axes = plt.subplots(1, len(encs), figsize=(6.0 * len(encs), 4.6),
                             squeeze=False)
    for ax, enc in zip(axes[0], encs):
        grid = np.full((len(all_sizes), len(all_colors)), np.nan)
        for si, size in enumerate(all_sizes):
            for b in curves[enc].get(size, []):
                ci = all_colors.index(b["instance"]["num_colors"])
                tts = _agg(b, "tts_99_to_solution_wall_seconds")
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
        # Optimum je Zeile (min TTS) markieren
        for si in range(len(all_sizes)):
            row = grid[si]
            if np.any(~np.isnan(row)):
                ci = int(np.nanargmin(row))
                ax.scatter([ci], [si], marker="*", s=220, color="white",
                           edgecolor="black", linewidth=0.8)
        # Werte annotieren
        for si in range(len(all_sizes)):
            for ci in range(len(all_colors)):
                if not np.isnan(grid[si, ci]):
                    ax.text(ci, si, f"{10**grid[si,ci]:.2g}", ha="center",
                            va="center", fontsize=7,
                            color="white" if grid[si, ci] > np.nanmean(grid)
                            else "black")
        fig.colorbar(im, ax=ax, label="log10 TTS_99 (wall) [s]")
    fig.suptitle("RQ3 - TTS_99-Heatmap (Stern = Optimum je Gittergroesse)",
                 fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    out = run_dir / "phase_transition_heatmap.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"Plot: {out}")


def visualize(run_dir):
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    results = summary["results"]
    plot_main_tts(run_dir, results)
    plot_panels(run_dir, results)
    plot_fillratio(run_dir, results)
    plot_heatmap(run_dir, results)


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_run_dir()
    if run_dir is None or not (run_dir / "summary.json").exists():
        print("[X] keine summary.json. Aufruf: python visualize.py [run_dir]")
        sys.exit(1)
    visualize(run_dir)


if __name__ == "__main__":
    main()
