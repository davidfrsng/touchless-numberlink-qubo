"""Mini-Orchestrator fuer das phase_transitioning_sa-Experiment (RQ3).

Faehrt das edge-Encoding ZWEIMAL nacheinander:
  1. MIT Preprocessing-Filter   (Default-Pipeline)
  2. OHNE Preprocessing-Filter  (--no-filter)

Damit lassen sich beide Aussagen zeigen:
  - der Farben-Trend (mehr Terminal-Paare -> kleineres QUBO -> leichter),
  - der Effekt des Preprocessings (QUBO-Groesse / TTS mit vs ohne Filter).

Reines SA auf der CPU, 0 QPU. Parameter sind in run.py hart einkodiert
(edge: SA 31 reads x 32000 sweeps, Penalty 1/1/0, CEGAR<=5).

Aufruf:  python run_edge_both.py
"""
import subprocess
import sys
from pathlib import Path

RUN = (Path(__file__).resolve().parents[2] / "experiments" / "phase_transitioning_sa" / "run.py")

JOBS = [
    (["--qubo=edge"], "MIT Preprocessing-Filter"),
    (["--qubo=edge", "--no-filter"], "OHNE Preprocessing-Filter"),
]

for args, desc in JOBS:
    print("=" * 72)
    print(f"phase_transitioning_sa  edge  -  {desc}")
    print("=" * 72)
    subprocess.run([sys.executable, "-u", str(RUN), *args], check=False)
