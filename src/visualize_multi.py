"""Stichprobe der Mehrfach-Lösungs-Instanzen visualisieren.

Aufruf: python visualize_multi.py {W}x{H}_{C}colors [num_samples]

Liest classification.json, wählt zufällig num_samples Instanzen aus
multiple_ids und plottet pro Instanz alle Lösungen nebeneinander.
"""
import os
import sys
import json
import random
from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import theme as _theme

_theme.apply()  # zentrales weisses BA-Theme global setzen

DEFAULT_PALETTE = [
    "#F54242", "#4287F5", "#42F54E", "#F5A442", "#F5E642",
    "#A442F5", "#42F5E0", "#F542B6", "#9CF542", "#F5C642",
]

IMAGES_DIR = Path(__file__).resolve().parent.parent / "results"


def draw_grid(ax, W, H, endpoints, grid2d, title):
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_aspect('equal')
    ax.axis('off')
    ax.set_facecolor(_theme.AXES_BG)
    ax.set_title(title, color=_theme.TEXT_COLOR, fontsize=10, pad=6)

    endpoint_color = {}
    for c, pair in enumerate(endpoints):
        for p in pair:
            endpoint_color[tuple(p)] = c

    for y in range(H):
        for x in range(W):
            gy = H - 1 - y
            color_idx = grid2d[y][x] if grid2d is not None else None
            bg = (DEFAULT_PALETTE[color_idx % len(DEFAULT_PALETTE)]
                  if color_idx is not None and color_idx >= 0
                  else _theme.EMPTY_CELL)
            rect = patches.FancyBboxPatch(
                (x + 0.05, gy + 0.05), 0.90, 0.90,
                boxstyle="round,pad=0.05",
                facecolor=bg, edgecolor=_theme.CELL_EDGE, linewidth=1)
            ax.add_patch(rect)

            if (x, y) in endpoint_color:
                c = endpoint_color[(x, y)]
                circ = plt.Circle(
                    (x + 0.5, gy + 0.5), 0.32,
                    color=DEFAULT_PALETTE[c % len(DEFAULT_PALETTE)],
                    zorder=5, ec=_theme.ENDPOINT_EDGE,
                    lw=_theme.ENDPOINT_EDGE_WIDTH)
                ax.add_patch(circ)

    _theme.draw_cell_frame(ax, W, H)


def main():
    if len(sys.argv) < 2:
        print("Aufruf: python visualize_multi.py {W}x{H}_{C}colors [num_samples]")
        sys.exit(1)

    config = sys.argv[1]
    num_samples = int(sys.argv[2]) if len(sys.argv) > 2 else 5

    base_dir = Path(__file__).resolve().parent.parent / "data" / "alle_instanzen" / config
    cls_path = base_dir / "classification.json"
    inst_path = base_dir / "instances.json"
    sol_path = base_dir / "solutions.json"

    for p in (cls_path, inst_path, sol_path):
        if not p.exists():
            print(f"{p} fehlt — bitte zuerst check_all.py ausführen.")
            sys.exit(1)

    with open(cls_path) as f:
        cls = json.load(f)
    with open(inst_path) as f:
        inst_data = json.load(f)
    with open(sol_path) as f:
        sol_data = json.load(f)

    multi = cls["multiple_ids"]
    if not multi:
        print(f"Keine Instanz mit >1 Lösung in {config}.")
        sys.exit(0)

    W, H = cls["width"], cls["height"]
    print(f"{len(multi)} Mehrfach-Lösungs-Instanzen verfügbar in {config}.")

    sample = random.sample(multi, min(num_samples, len(multi)))
    sample.sort(key=lambda m: m["id"])

    instances_by_id = {ins["id"]: ins for ins in inst_data["instances"]}
    sols_by_id = {s["id"]: s for s in sol_data["solutions"]}

    max_sols = max(m["count"] for m in sample)
    n_rows = len(sample)
    n_cols = max_sols + 1  # +1 for "leeres" Puzzle

    fig, axes = plt.subplots(
        n_rows, n_cols,
        figsize=(2.4 * n_cols, 2.4 * n_rows),
        squeeze=False)
    fig.patch.set_facecolor(_theme.FIG_BG)

    for row, m in enumerate(sample):
        iid = m["id"]
        endpoints = instances_by_id[iid]["endpoints"]
        sols = sols_by_id[iid]["solutions"]

        draw_grid(axes[row][0], W, H, endpoints, None,
                  f"#{iid} (Aufgabe)")
        for col in range(1, n_cols):
            ax = axes[row][col]
            if col - 1 < len(sols):
                draw_grid(ax, W, H, endpoints, sols[col - 1],
                          f"Lösung {col}")
            else:
                ax.axis('off')
                ax.set_facecolor(_theme.AXES_BG)

    plt.tight_layout()
    IMAGES_DIR.mkdir(exist_ok=True)
    out = IMAGES_DIR / f"multi_{config}.png"
    plt.savefig(out, dpi=150, bbox_inches='tight',
                facecolor=fig.get_facecolor())
    plt.show()
    print(f"Gespeichert: {out}")


if __name__ == "__main__":
    main()
