#!/bin/bash
# Hauptlauf des finalen Experiments auf dem CIP-Slurm-Cluster:
# 103 Instanzen, alle Phasen, alle 4 Arme, 10 Runs pro Arm.
#
# Aufruf (auf remote.cip.ifi.lmu.de):
#   cd ~/touchless-numberlink-qubo/slurm && mkdir -p logs
#   sbatch final_main.sbatch                          # neuer Lauf
#   sbatch final_main.sbatch --resume=<timestamp>     # nach Abbruch fortsetzen
# Weitere Argumente werden an run.py durchgereicht.
#SBATCH --job-name=ff-final-main
#SBATCH --partition=All
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=12
#SBATCH --time=2-00:00:00
#SBATCH --output=logs/%x_%j.out

set -eo pipefail
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUTF8=1
source "$HOME/venvs/flowfree/bin/activate"
# Token nur aus der geschuetzten Datei in die Umgebungsvariable (nie ausgeben)
if [ -f "$HOME/.dwave_token" ]; then
    export DWAVE_API_TOKEN="$(cat "$HOME/.dwave_token")"
fi
cd "${REPO:-$HOME/touchless-numberlink-qubo}"

echo "host: $(hostname)  job: $SLURM_JOB_ID  cpus: $SLURM_CPUS_PER_TASK  git: $(git rev-parse --short HEAD)"
python experiments/final_experiment/run.py --phase=all \
    --workers="$SLURM_CPUS_PER_TASK" "$@"
