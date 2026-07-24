# results/ — experiment outputs (thesis data)

One folder per experiment. Each holds the **single canonical run** whose numbers
appear 1:1 in the thesis; superseded/older runs are not part of the submission.
A run is a timestamped folder containing a `summary.json` (all metrics plus the
raw per-run data) and its rendered plots.

Special files:
- `qpu_budget.json` — total consumed D-Wave QPU time.
- `cell_vs_edge_qa/instance_hardness.json` — SAT-effort hardness ranking used for
  instance selection.

The tuning experiments keep **two** runs where the thesis reads different data
for different figures (the TTS plot and the chain-strength sweet-spot plot come
from different runs).

Every thesis figure/table can be regenerated from a run with the matching script
under `src/<experiment>/` — these read only `summary.json` and use **no QPU**.
