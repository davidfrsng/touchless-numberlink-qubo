"""Zeichnet eine Flow-Free-Instanz (optional mit Lösung).
Aufruf: python visualize.py [instance_modul]   (default: 5x5/normal/v1)

Importierbar: draw_instance(inst, solution=None, title=None, save=True, show=True).
"""
import os
import sys
import importlib.util
import matplotlib
matplotlib.use("Agg")  # non-interaktives Backend: kein tkinter-Crash beim
# Exit ("main thread is not in main loop" / Tcl_AsyncDelete). Alle Experimente
# speichern in Dateien (show=False); fuer interaktives Anzeigen show=True
# weiter unten faellt damit weg.
import matplotlib.pyplot as plt
import matplotlib.patches as patches

IMAGES_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "results",
)


def load_instance(arg):
    path = arg if arg.endswith(".py") else arg + ".py"
    spec = importlib.util.spec_from_file_location("inst", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _draw_on_ax(ax, inst, solution, title):
    """Zeichnet eine Instanz (optional mit Loesung) auf eine vorhandene Achse.
    Gemeinsamer Kern fuer Einzel- und Multi-Panel-Figuren."""
    WIDTH = inst.WIDTH
    HEIGHT = inst.HEIGHT
    COLOR_HEX = inst.COLOR_HEX
    get_endpoint_color = inst.get_endpoint_color

    ax.set_xlim(0, WIDTH)
    ax.set_ylim(0, HEIGHT)
    ax.set_aspect('equal')
    ax.axis('off')
    ax.set_facecolor('#111111')
    if title is not None:
        ax.set_title(title, color='white', fontsize=13, pad=10)

    for y in range(HEIGHT):
        for x in range(WIDTH):
            gy = HEIGHT - 1 - y

            bg = '#1a1a1a'
            if solution and (x, y) in solution and solution[(x, y)] >= 0:
                bg = COLOR_HEX[solution[(x, y)]]
            rect = patches.FancyBboxPatch(
                (x + 0.05, gy + 0.05), 0.90, 0.90,
                boxstyle="round,pad=0.05",
                facecolor=bg, edgecolor='#333333', linewidth=1
            )
            ax.add_patch(rect)

            c = get_endpoint_color(x, y)
            if c is not None:
                circle = plt.Circle(
                    (x + 0.5, gy + 0.5), 0.32,
                    color=COLOR_HEX[c], zorder=5
                )
                ax.add_patch(circle)


def draw_instance(inst, solution=None, title=None, save=True, show=True,
                  out_path=None, ax=None):
    """solution: dict (x,y) → farbe (optional).

    ax: optional vorhandene matplotlib-Achse. Wenn gesetzt, wird nur auf diese
    Achse gezeichnet (kein eigenes Figure, kein save/show) - fuer Multi-Panel-
    Figuren. Ansonsten verhaelt sich die Funktion wie bisher."""
    WIDTH = inst.WIDTH
    HEIGHT = inst.HEIGHT

    if title is None:
        title = f"Flow Free {WIDTH}x{HEIGHT}"

    if ax is not None:
        _draw_on_ax(ax, inst, solution, title)
        return ax

    fig, ax = plt.subplots(figsize=(WIDTH, HEIGHT))
    fig.patch.set_facecolor('#111111')
    _draw_on_ax(ax, inst, solution, title)

    plt.tight_layout()
    if save:
        if out_path is None:
            os.makedirs(IMAGES_DIR, exist_ok=True)
            out_path = os.path.join(IMAGES_DIR, "instance.png")
        else:
            os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        plt.savefig(out_path, dpi=150, bbox_inches='tight',
                    facecolor=fig.get_facecolor())
        print(f"Gespeichert als {out_path}")
    if show:
        plt.show()
    plt.close(fig)
    return out_path


if __name__ == "__main__":
    INSTANCE = sys.argv[1] if len(sys.argv) > 1 else "5x5/normal/v1"
    inst = load_instance(INSTANCE)
    safe = INSTANCE.replace(".py", "").replace("/", "_").replace("\\", "_")
    out = os.path.join(IMAGES_DIR, f"instance_{safe}.png")
    draw_instance(
        inst,
        title=f"Flow Free {inst.WIDTH}x{inst.HEIGHT} ({INSTANCE})",
        out_path=out,
    )
