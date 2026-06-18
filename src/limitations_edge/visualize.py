"""Plots fuer limitations_edge - 'Where is the wall?' + Future Work.

  1) limitations_grid.png - 4x2-Panel: x = {Gitter, max_chain, phys. Qubits,
     BQM-Variablen}, y = {TTS_99(QPU, log), Erfolgsrate}. Punkte gefaerbt nach
     Status (geloest / embeddbar-aber-chancenlos / nicht-embeddbar). Der REKORD
     je Dimension ist mit Stern markiert, die WAND (geht-nicht-mehr-Nachbar) als
     beschriftete senkrechte Linie -> die gerade-noch-loesbare/embeddbare Instanz
     ist im Plot klar erkennbar.
  2) limitations_connectivity.png - Future Work: (a) max_chain vs Hardware-
     Konnektivitaet (Grad) je Instanz ueber Chimera/Pegasus/Zephyr + Anker
     vollvernetzt (max_chain=1); (b) Embeddbarkeits-Decke (groesste BQM-Vars
     noch embeddbar) vs Grad. Zeigt: nicht die Qubit-ZAHL, sondern die
     KONNEKTIVITAET begrenzt die loesbare Instanzgroesse.

Aufruf:  python visualize.py [run_dir]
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

from analyze import analyze, rows_from_results  # gleiches Paket

ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS = ROOT / "results" / "limitations_edge"

C_SOLVED = "#009E73"     # geloest
C_FAILED = "#E69F00"     # embeddbar, aber QA chancenlos
C_NOEMB = "#999999"      # nicht embeddbar
REC_COLORS = "#D55E00"   # Rekord-Stern / Wand-Linie


def latest_run_dir():
    cands = [p for p in RESULTS.glob("*") if (p / "summary.json").exists()]
    return sorted(cands, key=lambda p: p.name)[-1] if cands else None


def _finite(v):
    return v is not None and isinstance(v, (int, float)) and math.isfinite(v)


def _label_voffset(ax, y, logy):
    """Vertikaler Text-Offset fuer die Stern-Beschriftung: liegt der Stern im
    oberen Bereich, zeigt das Label nach UNTEN (sonst clippt es am Rand)."""
    y0, y1 = ax.get_ylim()
    if logy and y0 > 0 and y1 > 0:
        lo, hi, v = math.log10(y0), math.log10(y1), math.log10(max(y, 1e-12))
        top = v > lo + 0.6 * (hi - lo)
    else:
        top = y > y0 + 0.6 * (y1 - y0)
    return (-10, "top") if top else (10, "bottom")


def _status(r, thr):
    if not r["embeddable"]:
        return "noemb"
    if not r.get("sat_solvable", True):
        return "infeasible"   # embeddbar, aber gar nicht loesbar -> nicht zeichnen
    if r["success_rate"] is not None and r["success_rate"] >= thr:
        return "solved"
    return "failed"


# x-Achsen und y-Achsen der 4x2-Matrix
XSPECS = [("area", "Gitter (Zellen W*H)"), ("max_chain", "max_chain"),
          ("phys_qubits", "phys. eingebettete Qubits"),
          ("bqm_vars", "BQM-Variablen (logisch)")]
YSPECS = [("tts_99_qpu", "TTS_99 (QPU) [s]", True),
          ("success_rate", "Erfolgsrate", False)]
# welcher Rekord gehoert auf welche x-Achse
REC_OF_X = {"area": "largest_grid_solved", "max_chain": "largest_maxchain_solved",
            "phys_qubits": "most_qubits_solved",
            "bqm_vars": "largest_embeddable"}


def plot_grid(run_dir, rows, records, thr):
    fig, axes = plt.subplots(2, 4, figsize=(20, 9.5))
    for yi, (ykey, ylab, logy) in enumerate(YSPECS):
        for xi, (xkey, xlab) in enumerate(XSPECS):
            ax = axes[yi][xi]
            # endliche y-Werte sammeln (fuer 'inf'-Platzierung am oberen Rand)
            finite_y = [r[ykey] for r in rows
                        if _finite(r.get(xkey)) and _finite(r.get(ykey))]
            ytop = (max(finite_y) * 5 if finite_y else 1.0)
            for r in rows:
                st = _status(r, thr)
                if st == "infeasible":
                    continue   # keine Loesung vorhanden -> kein QA-Datenpunkt
                x = r.get(xkey)
                if not _finite(x):
                    continue
                col = {"solved": C_SOLVED, "failed": C_FAILED,
                       "noemb": C_NOEMB}[st]
                y = r.get(ykey)
                if _finite(y):
                    ax.scatter([x], [y], color=col, s=42, alpha=0.85,
                               edgecolor="black", linewidth=0.4, zorder=3)
                elif ykey == "tts_99_qpu" and st == "failed":
                    # TTS=inf (Erfolg 0) -> offener Marker am oberen Rand
                    ax.scatter([x], [ytop], color=col, marker="v", s=42,
                               alpha=0.7, edgecolor="black", linewidth=0.4,
                               zorder=3)
            # Rekord-Stern (direkt am Datenpunkt beschriftet) + Wand-Linie
            rec = records.get(REC_OF_X[xkey], {})
            R, N = rec.get("record"), rec.get("boundary_neighbor")
            if R and _finite(R.get(xkey)):
                ry = R.get(ykey)
                if _finite(ry):
                    ax.scatter([R[xkey]], [ry], marker="*", s=420,
                               color=REC_COLORS, edgecolor="black", linewidth=1.0,
                               zorder=6)
                    # Label DIREKT am Stern (nicht schwebende Legende): adaptiver
                    # Offset, damit der Name auch bei Randsternen im Panel bleibt.
                    x0, x1 = ax.get_xlim()
                    right = R[xkey] > x0 + 0.6 * (x1 - x0)
                    dx, ha = (-10, "right") if right else (10, "left")
                    dy, va = _label_voffset(ax, ry, logy)
                    ax.annotate(R["instance"], (R[xkey], ry),
                                textcoords="offset points", xytext=(dx, dy),
                                fontsize=8, fontweight="bold", color=REC_COLORS,
                                ha=ha, va=va, zorder=7, annotation_clip=False,
                                bbox=dict(boxstyle="round,pad=0.15", fc="white",
                                          ec=REC_COLORS, alpha=0.85))
            if N and _finite(N.get(xkey)):
                ax.axvline(N[xkey], color=REC_COLORS, linestyle="--", linewidth=1.4,
                           alpha=0.8, zorder=2)
                ax.text(N[xkey], ax.get_ylim()[1] if not logy else ytop,
                        f" Wand: {N['instance']}", color=REC_COLORS, fontsize=8,
                        rotation=90, va="top", ha="left")
            if logy:
                ax.set_yscale("log")
            ax.set_xlabel(xlab)
            ax.set_ylabel(ylab)
            ax.grid(True, which="both", alpha=0.3)
    handles = [Line2D([0], [0], marker="o", color="w", markerfacecolor=c,
                      markeredgecolor="black", markersize=9, label=l)
               for c, l in [(C_SOLVED, f"geloest (succ>= {thr})"),
                            (C_FAILED, "embeddbar, QA chancenlos"),
                            (C_NOEMB, "nicht embeddbar")]]
    handles.append(Line2D([0], [0], marker="*", color="w",
                          markerfacecolor=REC_COLORS, markeredgecolor="black",
                          markersize=15, label="Rekord (groesstes geloest/embeddbar)"))
    handles.append(Line2D([0], [0], color=REC_COLORS, linestyle="--",
                          label="Wand (geht-nicht-mehr-Nachbar)"))
    fig.legend(handles=handles, loc="upper center", ncol=5, fontsize=10)
    fig.suptitle("limitations_edge - Where is the wall? (oben TTS_99, unten "
                 "Erfolgsrate; v am Rand = Erfolg 0 / TTS inf)", fontsize=14,
                 y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = run_dir / "limitations_grid.png"
    fig.savefig(out, dpi=130)
    plt.close(fig)
    print(f"Plot: {out}")


def plot_connectivity(run_dir, multitopo):
    if not multitopo or not multitopo.get("instances"):
        print("  [i] kein multitopo-Block -> Konnektivitaets-Plot uebersprungen")
        return
    hosts = [h for h in multitopo["hosts"] if not h.get("analytic")]
    hosts.sort(key=lambda h: h["degree"])
    host_names = [h["name"] for h in hosts]
    degrees = [h["degree"] for h in hosts]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6))

    # (a) max_chain vs Grad, eine Linie je Instanz
    cmap = plt.get_cmap("viridis")
    insts = multitopo["instances"]
    for i, r in enumerate(insts):
        ys = [r["per_host"].get(h, {}).get("max_chain") for h in host_names]
        xs = [d for d, y in zip(degrees, ys) if y is not None]
        yy = [y for y in ys if y is not None]
        if xs:
            ax1.plot(xs, yy, "-o", color=cmap(i / max(1, len(insts) - 1)),
                     alpha=0.7, markersize=4,
                     label=f"{r['instance']} ({r['bqm_vars']}V)")
    ax1.axhline(1, color=REC_COLORS, linestyle="--", linewidth=1.5,
                label="vollvernetzt (Grad=N-1) -> max_chain=1")
    ax1.set_xlabel("Hardware-Konnektivitaet (max. Knotengrad)")
    ax1.set_ylabel("max_chain (kuerzer = besser)")
    ax1.set_title("(a) Kettenlaenge sinkt mit Konnektivitaet")
    ax1.grid(True, alpha=0.3)
    ax1.legend(fontsize=6, ncol=2)

    # (b) Embeddbarkeits-Decke (groesste embeddbare BQM-Vars) vs Grad
    ceiling = []
    for h in host_names:
        embv = [r["bqm_vars"] for r in insts
                if r["per_host"].get(h, {}).get("embeddable")]
        ceiling.append(max(embv) if embv else 0)
    ax2.plot(degrees, ceiling, "-s", color="#0072B2", markersize=8)
    for d, c, hn in zip(degrees, ceiling, host_names):
        ax2.annotate(f"{hn}\n{c}V", (d, c), textcoords="offset points",
                     xytext=(0, 8), ha="center", fontsize=8)
    ax2.set_xlabel("Hardware-Konnektivitaet (max. Knotengrad)")
    ax2.set_ylabel("groesste embeddbare BQM-Variablenzahl")
    ax2.set_title("(b) Embeddbarkeits-Decke steigt mit Konnektivitaet\n"
                  "(vollvernetzt: unbegrenzt -> nur Qubit-Zahl limitiert)")
    ax2.grid(True, alpha=0.3)

    fig.suptitle("limitations_edge Future Work - bessere Konnektivitaet (nicht "
                 "mehr Qubits) loest groessere Instanzen", fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    out = run_dir / "limitations_connectivity.png"
    fig.savefig(out, dpi=130)
    plt.close(fig)
    print(f"Plot: {out}")


def visualize(run_dir):
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    cmp_path = run_dir / "comparison.json"
    if cmp_path.exists():
        cmp = json.loads(cmp_path.read_text(encoding="utf-8"))
    else:
        cmp = analyze(run_dir)
    rows = cmp.get("table") or rows_from_results(summary["results"])
    plot_grid(run_dir, rows, cmp["records"], cmp["threshold_solved"])
    plot_connectivity(run_dir, summary.get("multitopo"))


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_run_dir()
    if run_dir is None or not (run_dir / "summary.json").exists():
        print("[X] keine summary.json. Aufruf: python visualize.py [run_dir]")
        sys.exit(1)
    visualize(run_dir)


if __name__ == "__main__":
    main()
