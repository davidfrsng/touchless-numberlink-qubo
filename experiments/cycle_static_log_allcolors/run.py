"""cycle_static_log_allcolors - cycle_static_log, but every cycle in all colours.

Identical to experiments/cycle_static_log (log cycle term, same base run, failed
runs, triggers, iteration rule, seeds, temperature and control); only the CEGAR
branch forbids every detected loop not just in the colour in which it was found,
but in every colour in which all its edges have a variable
(cycle_static_local.core.expand_all_colors). Edge encoding only. Results go to
results/cycle_static_log_allcolors/. All options of
experiments/cycle_static_local/run.py are passed through.

  python experiments/cycle_static_log_allcolors/run.py --arms=sa_edge --workers=12
"""
import runpy
import sys
from pathlib import Path

RUN = Path(__file__).resolve().parents[1] / "cycle_static_local" / "run.py"

if __name__ == "__main__":
    sys.argv = [str(RUN), "--cycle_term=log", "--cycle_colors=all", *sys.argv[1:]]
    runpy.run_path(str(RUN), run_name="__main__")
