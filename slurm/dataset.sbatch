#!/bin/bash
# Gemeinsamer Datensatz (final_experiment + cycle_static_local, _log, _log_allcolors) auf dem
# CIP-Slurm-Cluster bauen und danach vollstaendig pruefen.
#
# Aufruf (auf remote.cip.ifi.lmu.de):
#   cd ~/touchless-numberlink-qubo/slurm && mkdir -p logs
#   sbatch dataset.sbatch                       # -> results/dataset
# Weitere Argumente werden an run.py durchgereicht (z. B. --out=...).
#SBATCH --job-name=ff-dataset
#SBATCH --partition=All
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=12
#SBATCH --time=0-12:00:00
#SBATCH --output=logs/%x_%j.out

set -eo pipefail
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUTF8=1
source "$HOME/venvs/flowfree/bin/activate"
cd "${REPO:-$HOME/touchless-numberlink-qubo}"

echo "host: $(hostname)  job: $SLURM_JOB_ID  cpus: $SLURM_CPUS_PER_TASK  git: $(git rev-parse --short HEAD)"
python experiments/dataset/run.py --workers="$SLURM_CPUS_PER_TASK" "$@"

DS=$(grep -m1 "^Datensatz-Verzeichnis:" "slurm/logs/${SLURM_JOB_NAME}_${SLURM_JOB_ID}.out" \
     | sed 's/^Datensatz-Verzeichnis: //')
echo "Check: $DS"
python experiments/dataset/tests/check_dataset.py "$DS" --all_raw --workers="$SLURM_CPUS_PER_TASK"
