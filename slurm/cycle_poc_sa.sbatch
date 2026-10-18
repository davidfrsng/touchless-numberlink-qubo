#!/bin/bash
# Erster echter Rechenjob: Zyklus-PoC (cell / SA) mit 2 Runs, ohne QPU.
#
# Aufruf (auf remote.cip.ifi.lmu.de):
#   cd ~/paper-flowfreeQUBO/slurm && mkdir -p logs && sbatch cycle_poc_sa.sbatch
#SBATCH --job-name=ff-poc-sa
#SBATCH --partition=All
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:30:00
#SBATCH --output=logs/%x_%j.out

set -eo pipefail
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUTF8=1
source "$HOME/venvs/flowfree/bin/activate"
cd "$HOME/paper-flowfreeQUBO"

echo "host: $(hostname)  job: $SLURM_JOB_ID  git: $(git rev-parse --short HEAD)"
python experiments/cycle_PoC/run.py --qubo=cell --solver=sa --num_runs=2
