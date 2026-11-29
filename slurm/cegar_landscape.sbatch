#!/bin/bash
# cegar_landscape on the CIP Slurm cluster: energy landscape of the rebuilt CEGAR QUBOs
# (experiments/cegar_landscape/README.md). No QPU access, no token needed.
#
# Usage (on remote.cip.ifi.lmu.de):
#   cd ~/touchless-numberlink-qubo/slurm && mkdir -p logs
#   sbatch cegar_landscape.sbatch                        # whole run
#   REPO=<other clone> sbatch cegar_landscape.sbatch     # run in another clone
# Further arguments are passed to run.py.
#SBATCH --job-name=ff-landscape
#SBATCH --partition=All
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=12
#SBATCH --time=08:00:00
#SBATCH --output=logs/%x_%j.out

set -eo pipefail
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUTF8=1 MPLBACKEND=Agg
source "$HOME/venvs/flowfree/bin/activate"
cd "${REPO:-$HOME/touchless-numberlink-qubo}"

echo "host: $(hostname)  job: $SLURM_JOB_ID  cpus: $SLURM_CPUS_PER_TASK  git: $(git rev-parse --short HEAD)"
python experiments/cegar_landscape/run.py --workers="$SLURM_CPUS_PER_TASK" "$@"
