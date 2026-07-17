"""Theoretical variable-count comparison of the cell vs edge encoding (0 QPU).

For square grids n x n it computes, per color, the number of
  (1) logical variables   and
  (2) total QUBO variables (logical + Rosenberg auxiliaries)
for both encodings and saves two square plots.

Since both encodings scale linearly in the number of colors k, all counts are
reported PER COLOR (k drops out); the absolute count is just k times these.

The counts come from the real build functions (qubo_cell / qubo_edge), loaded
directly by file path so no SAT / solver dependency is pulled in. Endpoints do
not affect the auxiliary count, so synthetic instances without endpoints give
the exact per-color structure.

Run:  python src/variables_theoretical.py [max_n]   (default max_n=12)
"""
import sys
import importlib.util
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
OUT = ROOT / "results" / "variables_theoretical"


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


qc = _load(SRC / "qubo" / "qubo_cell.py", "qubo_cell_standalone")
qe = _load(SRC / "qubo" / "qubo_edge.py", "qubo_edge_standalone")


class SyntheticInstance:
    """Minimal grid instance (no endpoints) implementing the interface the
    build functions need. One color (k=1) -> per-color counts."""

    def __init__(self, width, height, num_colors=1):
        self.WIDTH = width
        self.HEIGHT = height
        self.NUM_COLORS = num_colors
        self.ENDPOINTS = {}

    def variable_index(self, x, y, c):
        return (y * self.WIDTH + x) * self.NUM_COLORS + c

    def neighbors(self, x, y):
        out = []
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < self.WIDTH and 0 <= ny < self.HEIGHT:
                out.append((nx, ny))
        return out

    def is_endpoint(self, x, y, c):
        return False


def per_color_counts(width, height):
    """Returns per-color variable counts for both encodings on a width x height
    grid: cell_logical, cell_aux, cell_total, edge_logical (edge has no aux)."""
    inst = SyntheticInstance(width, height, num_colors=1)
    _, next_aux = qc.build_qubo_cell(inst, A=2.0, B=1.0, M=4.0, allowed=None)
    cell_logical = width * height          # |V| per color
    cell_total = next_aux[0]               # logical + Rosenberg aux
    cell_aux = cell_total - cell_logical
    edge_logical = len(qe.enumerate_edge_vars(inst, allowed=None))  # |E| per color
    return {
        "cell_logical": cell_logical,
        "cell_aux": cell_aux,
        "cell_total": cell_total,
        "edge_logical": edge_logical,
        "edge_total": edge_logical,        # edge: no aux
    }


CELL_COLOR = "#c0392b"   # red
EDGE_COLOR = "#2471a3"   # blue


def _plot(ns, cell_y, edge_y, ylabel, path):
    fig, ax = plt.subplots(figsize=(5.5, 5.5))
    ax.plot(ns, cell_y, "o-", color=CELL_COLOR, label="cell", linewidth=2,
            markersize=5)
    ax.plot(ns, edge_y, "s-", color=EDGE_COLOR, label="edge", linewidth=2,
            markersize=5)
    ax.set_xlabel(r"grid size ($n \times n$)")
    ax.set_ylabel(ylabel)
    ax.grid(True, which="both", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def main():
    max_n = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    ns = list(range(3, max_n + 1))
    OUT.mkdir(parents=True, exist_ok=True)

    rows = [per_color_counts(n, n) for n in ns]

    # table to stdout
    print(f"{'n':>3} {'cell_log':>9} {'cell_aux':>9} {'cell_tot':>9} "
          f"{'edge_log/tot':>13}")
    for n, r in zip(ns, rows):
        print(f"{n:>3} {r['cell_logical']:>9} {r['cell_aux']:>9} "
              f"{r['cell_total']:>9} {r['edge_logical']:>13}")

    _plot(ns,
          [r["cell_logical"] for r in rows],
          [r["edge_logical"] for r in rows],
          "logical variables per color",
          OUT / "logical_variables.png")

    _plot(ns,
          [r["cell_total"] for r in rows],
          [r["edge_total"] for r in rows],
          "total QUBO variables per color",
          OUT / "total_variables.png")

    print(f"\nsaved: {OUT / 'logical_variables.png'}")
    print(f"saved: {OUT / 'total_variables.png'}")


if __name__ == "__main__":
    main()
