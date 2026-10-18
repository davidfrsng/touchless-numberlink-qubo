"""Animiert das Loesen einer Flow-Free-Instanz: alle Farben wachsen
GLEICHZEITIG von einem Endpunkt zum anderen.

Aufruf: python animate_solution.py [instance_modul] [out.gif]
        (default: 5x5/normal/v1)

Design identisch zu visualize.py (gleiches Theme, gleiche Zell-Toenung,
gleiche Endpunkt-Kreise) - es wird pro Frame nur ein Teil der Pfade gezeichnet.
Die Loesung kommt aus dem SAT-Solver (sat/sat_solver.py).
"""
import os
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter

import theme as _theme
from visualize import load_instance, _draw_on_ax
from sat.sat_solver import solve_sat

_theme.apply()

IMAGES_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "results",
)

SUBSTEPS = 6      # Teilschritte pro Zelle (fluessiges Wachsen)
INTERVAL_MS = 60  # Zeit pro Teilschritt
HOLD_FRAMES = 25  # Standbild am Ende


def solution_paths(inst, solution):
    """Rekonstruiert pro Farbe die Zellfolge von Endpunkt A nach Endpunkt B."""
    paths = {}
    for c, pts in inst.ENDPOINTS.items():
        start, goal = pts[0], pts[1]
        path = [start]
        visited = {start}
        cur = start
        while cur != goal:
            for nb in inst.neighbors(*cur):
                if nb not in visited and solution.get(nb) == c:
                    path.append(nb)
                    visited.add(nb)
                    cur = nb
                    break
            else:
                raise RuntimeError(f"Pfad fuer Farbe {c} nicht rekonstruierbar")
        paths[c] = path
    return paths


def _state_at(paths, t):
    """Zustand bei "Fortschritt" t (in Zellen): Teil-Loesung + Teil-Kanten."""
    partial, edges = {}, []
    for c, path in paths.items():
        done = min(int(t), len(path) - 1)
        for (x, y) in path[:done + 1]:
            partial[(x, y)] = c
        for i in range(done):
            x1, y1 = path[i]
            x2, y2 = path[i + 1]
            edges.append((x1, y1, x2, y2, c))
        frac = min(t, len(path) - 1) - done
        if frac > 0:
            x1, y1 = path[done]
            x2, y2 = path[done + 1]
            edges.append((x1, y1, x1 + (x2 - x1) * frac,
                          y1 + (y2 - y1) * frac, c))
    return partial, edges


def animate(inst, solution, title=None, out_path=None):
    paths = solution_paths(inst, solution)
    max_len = max(len(p) for p in paths.values()) - 1
    n_grow = max_len * SUBSTEPS + 1

    fig, ax = plt.subplots(figsize=(inst.WIDTH, inst.HEIGHT))
    fig.patch.set_facecolor(_theme.FIG_BG)
    # kein Rand/keine Caption: Achse fuellt die ganze Figur
    fig.subplots_adjust(left=0, right=1, bottom=0, top=1)

    def frame(i):
        t = min(i, n_grow - 1) / SUBSTEPS
        partial, edges = _state_at(paths, t)
        ax.clear()
        _draw_on_ax(ax, inst, partial, title, edges)

    anim = FuncAnimation(fig, frame, frames=n_grow + HOLD_FRAMES,
                         interval=INTERVAL_MS)

    if out_path is None:
        out_path = os.path.join(IMAGES_DIR, "solve.gif")
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    anim.save(out_path, writer=PillowWriter(fps=1000 // INTERVAL_MS),
              dpi=100, savefig_kwargs={"facecolor": fig.get_facecolor()})
    plt.close(fig)
    print(f"Gespeichert als {out_path}")
    return out_path


if __name__ == "__main__":
    INSTANCE = sys.argv[1] if len(sys.argv) > 1 else "5x5/normal/v1"
    inst = load_instance(INSTANCE)
    solution, elapsed, iterations = solve_sat(inst)
    if solution is None:
        sys.exit("Instanz ist unloesbar - keine Animation moeglich.")
    safe = (INSTANCE.replace(".py", "").replace("\\", "/")
            .split("data/")[-1].replace("/", "_"))
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        IMAGES_DIR, f"solve_{safe}.gif")
    animate(inst, solution, out_path=out)
