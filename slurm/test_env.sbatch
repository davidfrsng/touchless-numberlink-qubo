#!/bin/bash
# Umgebungstest auf dem CIP-Slurm-Cluster: Python, Paketversionen, Git-Stand und
# Verbindung zur D-Wave-Cloud (nur Solver-Info, verbraucht KEINE QPU-Zeit).
#
# Aufruf (auf remote.cip.ifi.lmu.de):
#   cd ~/paper-flowfreeQUBO/slurm && mkdir -p logs && sbatch test_env.sbatch
#SBATCH --job-name=ff-test-env
#SBATCH --partition=All
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:10:00
#SBATCH --output=logs/%x_%j.out

set -eo pipefail
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUTF8=1
source "$HOME/venvs/flowfree/bin/activate"
# Token nur aus der geschuetzten Datei in die Umgebungsvariable (nie ausgeben)
if [ -f "$HOME/.dwave_token" ]; then
    export DWAVE_API_TOKEN="$(cat "$HOME/.dwave_token")"
fi
cd "$HOME/paper-flowfreeQUBO"

echo "host: $(hostname)  job: $SLURM_JOB_ID  cpus: $SLURM_CPUS_PER_TASK"
echo "git:  $(git rev-parse --short HEAD)"
python --version

python - <<'EOF'
import os
from importlib.metadata import version
for p in ("dwave-ocean-sdk", "dimod", "dwave-system", "dwave-samplers",
          "dwave-cloud-client", "minorminer", "python-sat", "numpy", "networkx"):
    print(f"  {p}=={version(p)}")
token = os.environ.get("DWAVE_API_TOKEN")
print("token gesetzt:", bool(token))
if token:
    from dwave.system import DWaveSampler
    s = DWaveSampler(token=token, solver="Advantage2_system1")
    print("solver:", s.solver.name, "| graph_id:", s.solver.graph_id,
          "| qubits:", len(s.nodelist))
EOF
echo "fertig"
