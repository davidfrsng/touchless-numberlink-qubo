"""cycle_static_log - cycle_static_local with the logarithmic cycle term.

Identical to experiments/cycle_static_local (same base run, failed runs,
triggers, iteration rule, seeds, temperature and control); only the CEGAR
branch forbids each detected cycle with qubo.cycle_log.add_cycle_penalty_log
(ceil(log2 r) - 1 auxiliaries) instead of the Rosenberg cascade (r - 1).
Results go to results/cycle_static_log/. All options of
experiments/cycle_static_local/run.py are passed through.

  python experiments/cycle_static_log/run.py --arms=sa_edge --workers=12
"""
import runpy
import sys
from pathlib import Path

RUN = Path(__file__).resolve().parents[1] / "cycle_static_local" / "run.py"

if __name__ == "__main__":
    sys.argv = [str(RUN), "--cycle_term=log", *sys.argv[1:]]
    runpy.run_path(str(RUN), run_name="__main__")
