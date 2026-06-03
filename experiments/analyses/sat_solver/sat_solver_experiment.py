"""SAT-Solver-Experiment: löst eine Instanz mit dem produktiven
SAT-Solver (Glucose3 + CEGAR), plottet die Lösung.

Wrapper auf src/sat/sat_solver.solve_sat.

Aufruf:
  python sat_solver_experiment.py <instance_path|WxH>

Outputs (in results/sat_solver/<size>/<version>/<timestamp>/):
  - sat_<instance>.png
  - summary.json
"""
import sys
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC / "sat"))
sys.path.insert(0, str(SRC))

from sat_solver import solve_sat, load_instance  # noqa: E402
from visualize import draw_instance  # noqa: E402

DEFAULT_INSTANCE_VERSION = {
    "4x4": "v1",
    "5x5": "v1",
    "6x6": "v4",
    "7x7": "v1",
    "8x8": "v1",
}


def _resolve_instance_arg(arg):
    if arg in DEFAULT_INSTANCE_VERSION:
        v = DEFAULT_INSTANCE_VERSION[arg]
        return str(ROOT / "data" / arg / "normal" / f"{v}.py")
    return arg


def main():
    if len(sys.argv) < 2:
        print("Aufruf: python sat_solver_experiment.py <instance_path|WxH>")
        sys.exit(1)

    inst_arg = _resolve_instance_arg(sys.argv[1])
    inst = load_instance(inst_arg)
    size = f"{inst.WIDTH}x{inst.HEIGHT}"
    instance_version = Path(inst_arg).stem

    RUN_DIR = (ROOT / "results" / "sat_solver" / size / instance_version
               / datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    RUN_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Instanz: {inst_arg} ({size}, {inst.NUM_COLORS} Farben)")
    print(f"Output:  {RUN_DIR}\n")

    solution, elapsed, iterations = solve_sat(inst)

    print(f"\n=== Ergebnis ===")
    print(f"CEGAR-Iterationen: {iterations}")
    print(f"Zeit:              {elapsed:.4f}s")

    if solution is None:
        print("[X] Keine Lösung.")
        sys.exit(1)

    print()
    for y in range(inst.HEIGHT):
        row = ""
        for x in range(inst.WIDTH):
            row += f"{solution[(x, y)]}  "
        print(" ", row)

    safe = Path(inst_arg).stem
    out = RUN_DIR / f"sat_{safe}.png"
    draw_instance(
        inst=inst,
        solution=solution,
        title=f"SAT auf {inst_arg} — {iterations} CEGAR-Iter, {elapsed*1000:.1f}ms",
        out_path=str(out),
        show=False,
    )

    summary = {
        "instance": inst_arg,
        "grid_width": inst.WIDTH,
        "grid_height": inst.HEIGHT,
        "num_colors": inst.NUM_COLORS,
        "cegar_iterations": iterations,
        "seconds": elapsed,
        "solution": {f"{x},{y}": int(c) for (x, y), c in solution.items()},
    }
    (RUN_DIR / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")

    print(f"\nGespeichert: {out}")
    print(f"Summary:     {RUN_DIR / 'summary.json'}")


if __name__ == "__main__":
    main()
