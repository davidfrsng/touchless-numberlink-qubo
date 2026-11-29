#!/bin/bash
# Zyklus-PoC 6x5/v1, endgueltige Messung (experiments/cycle_PoC/README.md):
#   control.py  Basis-QUBO gegen QUBO mit Zyklus-Term, SA 10000 / QA 50000 Reads pro QUBO
#   run.py      CEGAR gegen gepaarte Kontrolle, 100 Runs pro Arm
# fuer cell und edge, SA und QA. SA-Laeufe parallel (nur CPU), QA nacheinander
# (eine Buchung im Paper-QPU-Budget zur Zeit).
#
# Aufruf (auf remote.cip.ifi.lmu.de):
#   cd ~/touchless-numberlink-qubo/slurm && mkdir -p logs && sbatch cycle_poc_full.sbatch
#SBATCH --job-name=ff-poc-full
#SBATCH --partition=All
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=5
#SBATCH --time=0-12:00:00
#SBATCH --output=logs/%x_%j.out

set -o pipefail
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUTF8=1
source "$HOME/venvs/flowfree/bin/activate"
# Token nur aus der geschuetzten Datei in die Umgebungsvariable (nie ausgeben)
if [ -f "$HOME/.dwave_token" ]; then
    export DWAVE_API_TOKEN="$(cat "$HOME/.dwave_token")"
fi
cd "${REPO:-$HOME/touchless-numberlink-qubo}"
L="slurm/logs/${SLURM_JOB_NAME}_${SLURM_JOB_ID}"
echo "host: $(hostname)  job: $SLURM_JOB_ID  cpus: $SLURM_CPUS_PER_TASK  git: $(git rev-parse --short HEAD)"

pids=()
for enc in cell edge; do
    python experiments/cycle_PoC/control.py --qubo=$enc --solver=sa --reads=10000 > "${L}_control_${enc}_sa.log" 2>&1 &
    pids+=($!)
    python experiments/cycle_PoC/run.py --qubo=$enc --solver=sa --num_runs=100 > "${L}_run_${enc}_sa.log" 2>&1 &
    pids+=($!)
done

fail=0
for enc in cell edge; do
    echo "[$(date +%T)] control.py $enc QA"
    python experiments/cycle_PoC/control.py --qubo=$enc --solver=qa --reads=50000 > "${L}_control_${enc}_qa.log" 2>&1 || fail=1
    echo "[$(date +%T)] run.py $enc QA"
    python experiments/cycle_PoC/run.py --qubo=$enc --solver=qa --num_runs=100 > "${L}_run_${enc}_qa.log" 2>&1 || fail=1
done
for p in "${pids[@]}"; do
    wait "$p" || fail=1
done
echo "[$(date +%T)] fertig, Fehler: $fail"
grep -h "Summary:" "${L}"_*.log
exit $fail
