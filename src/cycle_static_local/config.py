"""Feste Parameter von cycle_static_local (Quelle: README.md des Experiments).

Alles, was hier nicht steht, kommt unveraendert aus final_experiment.config
(Penalties, Chain-Strength, Reads, Sweeps, Seeds, Embedding-Parameter, Budget).
"""
from final_experiment.config import ROOT

# Basis: der Hauptlauf des finalen Experiments. Iteration 1 jedes Runs ist der
# dort gespeicherte SampleSet.
BASE_RUN = ROOT / "results" / "final_experiment" / "2026-10-18_17-59-00"

ARMS = ("sa_cell", "sa_edge", "qa_cell", "qa_edge")
BRANCHES = ("cegar", "control")

# Hoechstens 10 Iterationen pro Run (Hauptlauf: 5), Iteration 1 inklusive.
CEGAR_MAX_ITER = 10

# QA nur bei dieser Annealing-Zeit (die beste Zeit pro Read im Hauptlauf).
QA_ANNEALING_TIME_US = 400

# SA-Temperatur (entschieden 2026-10-20): in beiden Zweigen fest der
# Standard-beta_range des Basis-QUBOs. Der erste Lauf (2026-10-19_15-19-14)
# nutzte den automatischen Verlauf, den die Zyklus-Terme im CEGAR-Zweig
# verschoben (heisses beta im Median x0.90).
SA_BETA_RANGE = "base"

# Status des Basis-Runs, der weiterlaeuft (gescheitert, kein Read bei E_min).
BASE_FAILED_STATUS = "no_ground_state"

CEGAR_STATUSES = ("solved", "no_cycle", "no_new_cycle", "exhausted",
                  "reembed_failed")
CONTROL_STATUSES = ("solved", "unsolved")
RUN_STATUSES = ("done", "no_trigger", "error")

RESULTS_DIRS = {
    "main": ROOT / "results" / "cycle_static_local",
    "smoke": ROOT / "results" / "cycle_static_local_smoke",
    "mock": ROOT / "results" / "cycle_static_local_mock",
}
