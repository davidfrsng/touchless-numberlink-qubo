"""Heatmap-Visualisierung fuer das Penalty-Tuning (0 QPU, aus grid_results).

Liest die summary.json eines penalty_tuning_<enc>-Laufs und zeichnet den
normierten Gap (mean_gap_rel_pct) ueber dem Penalty-Raster. Pro Zelle stehen
zwei Zahlen: oben der Gap [%], unten die SA-Erfolgsrate [%] (beide Teil des
Auswahlkriteriums). Zellen, die NICHT auf allen Instanzen eine gueltige
Grundzustandsloesung finden (valid_all=False), werden schraffiert + mit
hit_ground-Quote (k/n) markiert.

Der gewaehlte best_penalty bekommt einen Stern; ALLE Kombinationen mit demselben
(maximalen) Gap bekommen zusaetzlich einen goldenen Rahmen -> macht sichtbar,
dass das Optimum ein Plateau ist und der Stern per Tie-Break (kleinste
Absolutskala) gewaehlt wurde.

Die Bilder enthalten BEWUSST keinen Titel (Caption wird im BA-Text gesetzt).

  - cell: pro B EIN eigenes Bild (penalty_heatmap_B<b>.png), Achsen A x M.
  - edge: ein Bild (penalty_heatmap.png), Achsen A (Zeilen) x B (Spalten).

Aufruf:  python penalty_tuning_heatmap.py <pfad/zu/summary.json>
Ausgabe: PNG(s) im selben Ordner wie die summary.json.
"""
import sys
import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _grid_axis(rows, key):
    return sorted({r[key] for r in rows})


def _cell_at(rows, A, B, M):
    for r in rows:
        if r["A"] == A and r["B"] == B and r["M"] == M:
            return r
    return None


def _valid_gaps(rows):
    """Gaps NUR der auf allen Instanzen gueltigen Kombis (fuer die Farbskala -
    ungueltige Kombis koennen durch den Rosenberg-Cheat negativ/extrem sein)."""
    return [r["mean_gap_rel_pct"] for r in rows
            if r["valid_all"] and r.get("mean_gap_rel_pct") is not None]


def _draw_panel(ax, rows, y_key, y_vals, x_key, x_vals, fixed, best, best_gap,
                vmin, vmax, cmap, aspect="auto"):
    """Ein Heatmap-Panel: y_key (Zeilen) x x_key (Spalten), Farbe = Gap%.
    NUR gueltige Kombis werden eingefaerbt; ungueltige bleiben grau + schraffiert
    (so verzerren ihre extremen Gaps die gemeinsame Skala nicht). Pro Zelle:
    Gap [%] oben, SA-Erfolg [%] unten. Stern = gewaehlter best_penalty,
    goldener Rahmen = gleicher (maximaler) Gap (Optimum-Plateau / Tie)."""
    grid = np.full((len(y_vals), len(x_vals)), np.nan)
    for i, yv in enumerate(y_vals):
        for j, xv in enumerate(x_vals):
            sel = {y_key: yv, x_key: xv, **fixed}
            r = _cell_at(rows, sel["A"], sel["B"], sel["M"])
            if r and r["valid_all"] and r.get("mean_gap_rel_pct") is not None:
                grid[i, j] = r["mean_gap_rel_pct"]
    im = ax.imshow(grid, origin="lower", aspect=aspect, cmap=cmap,
                   vmin=vmin, vmax=vmax)
    ax.set_xticks(range(len(x_vals)))
    ax.set_xticklabels([f"{v:g}" for v in x_vals])
    ax.set_yticks(range(len(y_vals)))
    ax.set_yticklabels([f"{v:g}" for v in y_vals])
    ax.set_xlabel(x_key)
    ax.set_ylabel(y_key)
    span = (vmax - vmin) or 1.0
    for i, yv in enumerate(y_vals):
        for j, xv in enumerate(x_vals):
            sel = {y_key: yv, x_key: xv, **fixed}
            r = _cell_at(rows, sel["A"], sel["B"], sel["M"])
            if r is None:
                continue
            valid = r["valid_all"]
            if not valid:
                # ungueltig: grau fuellen + schraffieren + hit_ground-Quote
                ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1,
                                           facecolor="#ececec", hatch="///",
                                           edgecolor="#9a9a9a", linewidth=0.6,
                                           zorder=1))
                ax.text(j, i, f"✗ {r['n_hit_ground']}/{r['n_total']}",
                        ha="center", va="center", fontsize=8, color="#555555",
                        zorder=4)
            else:
                gap = r["mean_gap_rel_pct"]
                sr = r.get("mean_sa_success", 0.0) * 100
                color = "white" if (gap - vmin) / span < 0.5 else "black"
                ax.text(j, i, f"{gap:.0f}", ha="center", va="bottom",
                        fontsize=10, fontweight="bold", color=color, zorder=4)
                ax.text(j, i, f"SA {sr:.0f}%", ha="center", va="top",
                        fontsize=6.5, color=color, zorder=4)
                # goldener Rahmen: gleicher maximaler Gap = Tie / Optimum-Plateau
                if best_gap is not None and abs(gap - best_gap) < 1e-6:
                    ax.add_patch(plt.Rectangle(
                        (j - 0.5, i - 0.5), 1, 1, fill=False,
                        edgecolor="gold", linewidth=3.0, zorder=5))
            # Stern fuer den gewaehlten best_penalty - in die obere rechte Ecke
            # versetzt, damit er die Gap-/SA-Zahlen nicht ueberdeckt.
            if (sel["A"] == best["A"] and sel["B"] == best["B"]
                    and sel["M"] == best["M"]):
                ax.scatter([j + 0.32], [i + 0.32], marker="*", s=300,
                           color="gold", edgecolor="black", linewidth=1.2,
                           zorder=6)
    return im


def visualize(summary_path):
    summary_path = Path(summary_path)
    s = json.loads(summary_path.read_text(encoding="utf-8"))
    rows = s["grid_results"]
    best = s["best_penalty"]
    is_edge = all(r["M"] == 0 for r in rows)

    # Gemeinsame Farbskala ueber ALLE Panels, NUR aus gueltigen Kombis.
    gaps = _valid_gaps(rows)
    vmin, vmax = (min(gaps), max(gaps)) if gaps else (0.0, 1.0)
    best_gap = max(gaps) if gaps else None  # maximaler Gap -> Tie-Markierung
    if vmin == vmax:
        vmin, vmax = vmin - 1, vmax + 1
    cmap = plt.get_cmap("viridis").copy()
    cmap.set_bad("#d9d9d9")
    cbar_label = "mean normalized gap [%]"
    out_dir = summary_path.parent

    if is_edge:
        # Horizontales Layout: A (8 Werte) auf der x-Achse, B (3 Werte) auf der
        # y-Achse -> breites statt hohes Bild.
        A_vals, B_vals = _grid_axis(rows, "A"), _grid_axis(rows, "B")
        fig, ax = plt.subplots(figsize=(11, 4), constrained_layout=True)
        im = _draw_panel(ax, rows, "B", B_vals, "A", A_vals, {"M": 0.0}, best,
                         best_gap, vmin, vmax, cmap, aspect="equal")
        fig.colorbar(im, ax=ax, label=cbar_label)
        out = out_dir / "penalty_heatmap.png"
        fig.savefig(out, dpi=160)
        plt.close(fig)
        print(f"Plot: {out}")
    else:
        # cell: pro B EIN eigenes Bild (getrennt, ohne Titel).
        A_vals = _grid_axis(rows, "A")
        B_vals = _grid_axis(rows, "B")
        M_vals = _grid_axis(rows, "M")
        # Alle Cell-Panels teilen dieselbe Farbskala -> die Colorbar wird NUR auf
        # dem letzten Panel (B=4) gezeichnet (fuer die Nebeneinander-Darstellung
        # in der BA, damit die Skala nicht 3x erscheint). Gleiche figsize fuer
        # alle -> identische Aussengroesse, saubere Ausrichtung in einer Reihe.
        for B in B_vals:
            fig, ax = plt.subplots(figsize=(6.2, 6.8), constrained_layout=True)
            im = _draw_panel(ax, rows, "A", A_vals, "M", M_vals, {"B": B}, best,
                             best_gap, vmin, vmax, cmap)
            if B == B_vals[-1]:
                fig.colorbar(im, ax=ax, label=cbar_label)
            out = out_dir / f"penalty_heatmap_B{B:g}.png"
            fig.savefig(out, dpi=160)
            plt.close(fig)
            print(f"Plot: {out}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Aufruf: python penalty_tuning_heatmap.py <summary.json>")
        sys.exit(1)
    visualize(sys.argv[1])
