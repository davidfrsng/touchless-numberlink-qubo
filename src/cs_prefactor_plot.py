"""cs_prefactor-Sweet-Spot fuer das QA-Tuning (0 QPU, aus search_history).

Plottet den Train-Score ueber dem chain-strength-Prefaktor (cs_prefactor). Zwei
Kurven: der erste Scan (Standard-Anneal) und die Refine-Runde (am getunten
Pause-Schedule). Der gewaehlte cs_prefactor ist mit einem Stern markiert.

Nur fuer Laeufe mit gefuellter search_history moeglich (z.B. qa_tuning_edge);
ein skip_scan-Lauf (qa_tuning_cell) hat keine Scan-Daten -> wird uebersprungen.

Aufruf:  python cs_prefactor_plot.py [summary.json]
Ausgabe: cs_prefactor_sweetspot.png (in results/).
"""
import sys
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = ROOT / "results/qa_tuning_edge/_generalization/2026-06-09_20-27-03/summary.json"


def _cs_of(params):
    """erste Zahl im params-String '(1.6, (...), ...)' = cs_prefactor."""
    return float(params.strip("()").split(",")[0])


def _points(hist, phase):
    pts = [(float(e["value"]), e["mean_score"]) for e in hist
           if e.get("phase") == phase and e.get("dim") == "cs_prefactor"]
    return sorted(pts)


def visualize(summary_path):
    summary_path = Path(summary_path)
    s = json.loads(summary_path.read_text(encoding="utf-8"))
    hist = s.get("search_history", [])
    if not hist:
        print(f"[!] leere search_history ({summary_path.parent.name}) - "
              "kein cs-Scan vorhanden, uebersprungen.")
        return

    scan = _points(hist, "scan")
    refine = _points(hist, "refine")
    # Init-Punkt (Default-cs) zum Scan ergaenzen.
    for e in hist:
        if e.get("phase") == "init":
            scan.append((_cs_of(e["params"]), e["mean_score"]))
    scan = sorted(set(scan))
    # Refine bei chosen cs verankern (war als Anneal-Scan-Bestwert gemessen).
    chosen = s["best_config"]["cs_prefactor"]
    if refine and all(abs(c - chosen) > 1e-9 for c, _ in refine):
        refine.append((chosen, s["best_config"]["train_mean_score"]))
        refine = sorted(refine)

    fig, ax = plt.subplots(figsize=(7, 5), constrained_layout=True)
    if scan:
        ax.plot(*zip(*scan), "o-", color="#9ecae1",
                label="initial scan (standard anneal)")
    if refine:
        ax.plot(*zip(*refine), "s-", color="#2c7fb8",
                label="refine (tuned anneal)")
        cy = dict(refine).get(chosen)
        if cy is not None:
            ax.scatter([chosen], [cy], marker="*", s=320, color="gold",
                       edgecolor="black", linewidth=1.2, zorder=6,
                       label=f"chosen cs = {chosen:g}")
    ax.set_xlabel(r"chain-strength prefactor $cs$")
    ax.set_ylabel("train score")
    ax.grid(ls=":", lw=0.5, alpha=0.5)
    ax.legend(fontsize=8)

    out = ROOT / "results" / "cs_prefactor_sweetspot.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    print(f"Plot: {out}")


if __name__ == "__main__":
    visualize(sys.argv[1] if len(sys.argv) > 1 else DEFAULT)
