"""A x B-Heatmaps des cell-Penalty-Tunings, eine pro M (0 QPU, aus summary.json).

Fuer jeden Ziel-M-Wert ein Bild: Achsen A (x) x B (y), Farbe = normierter Gap
[%] (nur fuer Kombis mit Grundzustand auf ALLEN Instanzen). Infeasible Zellen
sind grau schraffiert + mit hit_ground-Quote (k/n) markiert. Zellen mit dem
global maximalen Gap (Plateau) bekommen einen goldenen Rahmen, die gewaehlte
best_penalty zusaetzlich einen Stern. Kein Titel (Caption im BA-Text).

Aufruf:  python penalty_heatmap_cell_AB.py [summary.json] [M1,M2,...]
Ausgabe: results/penalty_cell_M<m>.png je Ziel-M.
"""
import sys
import json
import glob
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
M_TARGETS = [3.0, 4.0, 6.0, 8.0]


def visualize(summary_path, m_targets):
    s = json.loads(Path(summary_path).read_text(encoding="utf-8"))
    rows = s["grid_results"]
    best = s.get("best") or s.get("best_penalty") or {}
    A_vals = sorted({r["A"] for r in rows})
    B_vals = sorted({r["B"] for r in rows})
    idx = {(r["A"], r["B"], r["M"]): r for r in rows}
    # global max Gap ueber ALLE gueltigen Kombis (Plateau-Markierung)
    gmax = max((r["mean_gap_rel_pct"] for r in rows
                if r.get("valid_all") and r.get("mean_gap_rel_pct") is not None),
               default=None)

    for M in m_targets:
        grid = np.full((len(B_vals), len(A_vals)), np.nan)
        for i, B in enumerate(B_vals):
            for j, A in enumerate(A_vals):
                r = idx.get((A, B, float(M)))
                if r and r.get("valid_all") and r.get("mean_gap_rel_pct") is not None:
                    grid[i, j] = r["mean_gap_rel_pct"]

        fig, ax = plt.subplots(figsize=(6.2, 5), constrained_layout=True)
        im = ax.imshow(grid, origin="lower", cmap="viridis", aspect="auto")
        ax.set_xticks(range(len(A_vals)))
        ax.set_xticklabels([f"{a:g}" for a in A_vals])
        ax.set_yticks(range(len(B_vals)))
        ax.set_yticklabels([f"{b:g}" for b in B_vals])
        ax.set_xlabel("A")
        ax.set_ylabel("B")

        for i, B in enumerate(B_vals):
            for j, A in enumerate(A_vals):
                r = idx.get((A, B, float(M)))
                if r is None:
                    continue
                feasible = (r.get("valid_all")
                            and r.get("mean_gap_rel_pct") is not None)
                if feasible:
                    ax.text(j, i, f"{r['mean_gap_rel_pct']:.0f}%\nSA{r['mean_sa_success']*100:.0f}%",
                            ha="center", va="center", fontsize=7, color="white")
                    if gmax is not None and abs(r["mean_gap_rel_pct"] - gmax) < 1e-9:
                        ax.add_patch(plt.Rectangle(
                            (j - 0.5, i - 0.5), 1, 1, fill=False,
                            edgecolor="gold", lw=2.5, zorder=4))
                else:
                    ax.add_patch(plt.Rectangle(
                        (j - 0.5, i - 0.5), 1, 1, facecolor="#ececec",
                        hatch="///", edgecolor="#9a9a9a", lw=0, zorder=2))
                    ax.text(j, i, f"{r['n_hit_ground']}/{r['n_total']}",
                            ha="center", va="center", fontsize=7, color="#555",
                            zorder=3)

        if best.get("M") == float(M) and best.get("A") in A_vals and best.get("B") in B_vals:
            ax.scatter([A_vals.index(best["A"]) - 0.32],
                       [B_vals.index(best["B"]) + 0.30],
                       marker="*", s=230, color="gold", edgecolor="black",
                       linewidth=1.2, zorder=6)

        fig.colorbar(im, ax=ax, label="mean normalized gap [%]")
        out = ROOT / "results" / f"penalty_cell_M{M:g}.png"
        fig.savefig(out, dpi=160)
        plt.close(fig)
        print(f"Plot: {out}")


if __name__ == "__main__":
    sp = (sys.argv[1] if len(sys.argv) > 1 else
          sorted(glob.glob(str(ROOT / "results/penalty_tuning_cell/*/summary.json")))[-1])
    mt = ([float(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2
          else M_TARGETS)
    visualize(sp, mt)
