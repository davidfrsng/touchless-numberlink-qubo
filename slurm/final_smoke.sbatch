#!/bin/bash
# Smoke-Test des finalen Experiments auf dem CIP-Slurm-Cluster (Abschnitt 13):
# 5 Instanzen, alle Phasen, alle 4 Arme, 1 Run pro Arm.
#
# Aufruf (auf remote.cip.ifi.lmu.de):
#   cd ~/paper-flowfreeQUBO/slurm && mkdir -p logs
#   sbatch final_smoke.sbatch --mock-qpu      # ohne QPU (Mock)
#   sbatch final_smoke.sbatch                 # mit echter QPU (wenige Sekunden)
# Weitere Argumente werden an run.py durchgereicht (z.B. --resume=<timestamp>).
#SBATCH --job-name=ff-final-smoke
#SBATCH --partition=All
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x_%j.out

set -eo pipefail
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUTF8=1
source "$HOME/venvs/flowfree/bin/activate"
# Token nur aus der geschuetzten Datei in die Umgebungsvariable (nie ausgeben)
if [ -f "$HOME/.dwave_token" ]; then
    export DWAVE_API_TOKEN="$(cat "$HOME/.dwave_token")"
fi
cd "$HOME/paper-flowfreeQUBO"

echo "host: $(hostname)  job: $SLURM_JOB_ID  cpus: $SLURM_CPUS_PER_TASK  git: $(git rev-parse --short HEAD)"
python experiments/final_experiment/run.py --smoke --phase=all \
    --workers="$SLURM_CPUS_PER_TASK" "$@"
