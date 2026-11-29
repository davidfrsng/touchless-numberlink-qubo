#!/bin/bash
# embedding_chains on the CIP Slurm cluster: new minorminer embeddings of both encodings
# (seeds 100-104, parameters of the main run) and the analysis of the chain lengths
# (experiments/embedding_chains/README.md). No QPU access, no token needed.
#
# Usage (on remote.cip.ifi.lmu.de):
#   cd ~/touchless-numberlink-qubo/slurm && mkdir -p logs
#   sbatch embedding_chains.sbatch                        # whole run
#   REPO=<other clone> sbatch embedding_chains.sbatch     # run in another clone
# Further arguments are passed to run.py.
#SBATCH --job-name=ff-emb-chains
#SBATCH --partition=All
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=12
#SBATCH --time=06:00:00
#SBATCH --output=logs/%x_%j.out

set -eo pipefail
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUTF8=1 MPLBACKEND=Agg
source "$HOME/venvs/flowfree/bin/activate"
cd "${REPO:-$HOME/touchless-numberlink-qubo}"

echo "host: $(hostname)  job: $SLURM_JOB_ID  cpus: $SLURM_CPUS_PER_TASK  git: $(git rev-parse --short HEAD)"
python experiments/embedding_chains/run.py --workers="$SLURM_CPUS_PER_TASK" "$@"
