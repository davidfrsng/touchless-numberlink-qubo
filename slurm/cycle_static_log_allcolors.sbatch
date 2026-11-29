#!/bin/bash
# cycle_static_log_allcolors auf dem CIP-Slurm-Cluster: wie cycle_static_log, aber jeder
# Zyklus in allen Farben verboten, nur Edge (experiments/cycle_static_log_allcolors/README.md).
# Danach prueft tests/check_run.py das Ergebnis gegen die Rohdaten.
#
# Aufruf (auf remote.cip.ifi.lmu.de):
#   cd ~/touchless-numberlink-qubo/slurm && mkdir -p logs
#   sbatch cycle_static_log_allcolors.sbatch                         # ganzer Lauf
#   sbatch cycle_static_log_allcolors.sbatch --resume=<timestamp>    # nach Abbruch
#   sbatch cycle_static_log_allcolors.sbatch --smoke --arms=sa_edge \
#          --instances=5x6_normal_v1 --run_indices=0,1,2,3   # kleiner Test (nur SA)
# Weitere Argumente werden an run.py durchgereicht.
#SBATCH --job-name=ff-cycle-logall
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
python experiments/cycle_static_log_allcolors/run.py --phase=all \
    --workers="$SLURM_CPUS_PER_TASK" "$@"

# Run-Verzeichnis dieses Jobs aus dem eigenen Log (nicht einfach das neueste:
# parallele Jobs wuerden sich sonst gegenseitig pruefen)
RD=$(grep -m1 "^Run-Verzeichnis:" "slurm/logs/${SLURM_JOB_NAME}_${SLURM_JOB_ID}.out" \
     | sed 's/^Run-Verzeichnis: //')
echo "Check: $RD"
python experiments/cycle_static_local/tests/check_run.py "$RD"
