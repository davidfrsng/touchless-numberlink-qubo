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
import theme as _theme

_theme.apply()  # zentrales weisses BA-Theme global setzen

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


def _draw_on_ax(ax, inst, solution, title, edges=None):
    """Zeichnet eine Instanz (optional mit Loesung) auf eine vorhandene Achse.
    Gemeinsamer Kern fuer Einzel- und Multi-Panel-Figuren.

    edges: optionale Liste aktiver Kanten [(x1, y1, x2, y2, color), ...]. Wenn
    gesetzt (Edge-Encoding), werden NUR diese aktiven Kanten als Verbindung
    gezeichnet - zwei gleichfarbige Zellen ohne aktive Kante bleiben sichtbar
    getrennt. Ist edges None, werden wie bisher alle benachbarten gleichfarbigen
    Zellen verbunden (Cell-Encoding)."""
    WIDTH = inst.WIDTH
    HEIGHT = inst.HEIGHT
    COLOR_HEX = inst.COLOR_HEX
    get_endpoint_color = inst.get_endpoint_color

    ax.set_xlim(0, WIDTH)
    ax.set_ylim(0, HEIGHT)
    ax.set_aspect('equal')
    ax.axis('off')
    ax.set_facecolor(_theme.AXES_BG)
    if title is not None:
        ax.set_title(title, color=_theme.TEXT_COLOR, fontsize=13, pad=10)

    def gy(y):
        return HEIGHT - 1 - y

    # 1) Zell-Hintergrund: leere Zelle hellgrau, belegte Zelle leicht in ihrer
    #    Farbe getoent (transparent) - der typische Flow-Free-Look.
    for y in range(HEIGHT):
        for x in range(WIDTH):
            if solution and (x, y) in solution and solution[(x, y)] >= 0:
                ax.add_patch(patches.Rectangle(
                    (x, gy(y)), 1, 1, facecolor=COLOR_HEX[solution[(x, y)]],
                    alpha=_theme.CELL_TINT_ALPHA, edgecolor='none', zorder=0))
            else:
                ax.add_patch(patches.Rectangle(
                    (x, gy(y)), 1, 1, facecolor=_theme.EMPTY_CELL,
                    edgecolor='none', zorder=0))

    # 2) Gitterlinien (dezent)
    for x in range(WIDTH + 1):
        ax.plot([x, x], [0, HEIGHT], color=_theme.CELL_EDGE,
                linewidth=_theme.GRID_LINE_WIDTH, zorder=1)
    for y in range(HEIGHT + 1):
        ax.plot([0, WIDTH], [y, y], color=_theme.CELL_EDGE,
                linewidth=_theme.GRID_LINE_WIDTH, zorder=1)

    # 3) Flow-Pfade: dicke runde Linie als Verbindung.
    if edges is not None:
        # Edge-Encoding: NUR die aktiven Kanten zeichnen (ehrliche Struktur).
        for (x1, y1, x2, y2, c) in edges:
            ax.plot([x1 + 0.5, x2 + 0.5], [gy(y1) + 0.5, gy(y2) + 0.5],
                    color=COLOR_HEX[c], linewidth=_theme.PATH_WIDTH_PT,
                    solid_capstyle='round', solid_joinstyle='round', zorder=3)
    elif solution:
        # Cell-Encoding: alle benachbarten gleichfarbigen Zellen verbinden.
        seen = set()
        for (x, y), c in solution.items():
            if c < 0:
                continue
            cx, cy = x + 0.5, gy(y) + 0.5
            for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                nb = (x + dx, y + dy)
                if solution.get(nb) == c:
                    key = frozenset(((x, y), nb))
                    if key in seen:
                        continue
                    seen.add(key)
                    ax.plot([cx, nb[0] + 0.5], [cy, gy(nb[1]) + 0.5],
                            color=COLOR_HEX[c], linewidth=_theme.PATH_WIDTH_PT,
                            solid_capstyle='round', solid_joinstyle='round',
                            zorder=3)

    # 4) Endpunkte: grosse, randlose Kreise
    for y in range(HEIGHT):
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            if c is not None:
                ax.add_patch(plt.Circle(
                    (x + 0.5, gy(y) + 0.5), _theme.ENDPOINT_RADIUS,
                    facecolor=COLOR_HEX[c], edgecolor='none', zorder=5))

    # 5) schwarzer Rahmen um die ganze Instanz
    _theme.draw_cell_frame(ax, WIDTH, HEIGHT)


def draw_instance(inst, solution=None, title=None, save=True, show=True,
                  out_path=None, ax=None, edges=None):
    """solution: dict (x,y) → farbe (optional).

    edges: optionale Liste aktiver Kanten [(x1, y1, x2, y2, color), ...] fuer das
    Edge-Encoding (siehe active_edges_for_plot in qubo_edge). Wenn gesetzt, werden
    nur diese aktiven Kanten gezeichnet statt alle gleichfarbigen Nachbarn.

    ax: optional vorhandene matplotlib-Achse. Wenn gesetzt, wird nur auf diese
    Achse gezeichnet (kein eigenes Figure, kein save/show) - fuer Multi-Panel-
    Figuren. Ansonsten verhaelt sich die Funktion wie bisher."""
    WIDTH = inst.WIDTH
    HEIGHT = inst.HEIGHT

    if title is None:
        title = f"Flow Free {WIDTH}x{HEIGHT}"

    if ax is not None:
        _draw_on_ax(ax, inst, solution, title, edges)
        return ax

    fig, ax = plt.subplots(figsize=(WIDTH, HEIGHT))
    fig.patch.set_facecolor(_theme.FIG_BG)
    _draw_on_ax(ax, inst, solution, title, edges)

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
