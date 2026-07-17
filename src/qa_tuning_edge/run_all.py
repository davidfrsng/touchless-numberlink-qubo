"""Orchestrator fuer das qa_tuning_edge-Experiment: fuehrt die drei Stufen
nacheinander aus.

  Stufe Penalty (F1+F2): penalty_tuning_edge/run.py -> results/penalty_tuning_edge/
                         (klassisch, 0 QPU)
  Stufe Rest      (F3): run.py             -> summary/analysis/PNG (QPU)

run.py liest die neueste penalty_tuning_edge-best_penalty automatisch. Beide
Stufen sind auch EINZELN ausfuehrbar - dieses Script ist nur die Verkettung.

Aufruf:
  python run_all.py                       # Penalty-Stufe + cs/anneal-Stufe
  python run_all.py --skip_penalty        # nur run.py (nutzt neuestes penalty_tuning_edge)
  python run_all.py --penalty_only        # nur penalty_tuning_edge/run.py

  Zusaetzliche --KEY=VALUE werden an run.py (F3) durchgereicht, z.B.
  python run_all.py --budget_s=800 --refine=true
"""
import sys
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP_DIR = HERE.parents[1] / "experiments" / "qa_tuning_edge"


PENALTY_RUN = EXP_DIR.parent / "penalty_tuning_edge" / "run.py"


def _run(script_path, extra):
    cmd = [sys.executable, "-u", str(script_path)] + extra
    print(f"\n>>> {script_path.name} {' '.join(extra)}\n", flush=True)
    r = subprocess.run(cmd)
    if r.returncode != 0:
        print(f"[X] {script_path.name} mit Code {r.returncode} beendet - "
              "Abbruch.", flush=True)
        sys.exit(r.returncode)


def main():
    args = sys.argv[1:]
    skip_penalty = "--skip_penalty" in args
    penalty_only = "--penalty_only" in args
    passthrough = [a for a in args
                   if a not in ("--skip_penalty", "--penalty_only")]

    # Penalty-Argumente (n_instances/sa_reads/sa_sweeps/no-filter) gehen an F1+F2;
    # der Rest an run.py (F3).
    pen_keys = ("--n_instances", "--sa_reads", "--sa_sweeps", "--no-filter")
    pen_args = [a for a in passthrough
                if a == "--no-filter" or a.split("=", 1)[0] in pen_keys]
    rest_args = [a for a in passthrough if a not in pen_args]

    if not skip_penalty:
        _run(PENALTY_RUN, pen_args)
    if not penalty_only:
        _run(EXP_DIR / "run.py", rest_args)
    print("\n[run_all] fertig.", flush=True)


if __name__ == "__main__":
    main()
