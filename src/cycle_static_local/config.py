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

# Zyklus-Term des cegar-Zweigs: "cascade" = Rosenberg-Kaskade mit r - 1 Aux
# (cycle_static_local), "log" = qubo/cycle_log.py mit ceil(log2 r) - 1 Aux
# (experiments/cycle_static_log). Sonst ist das Experiment identisch.
CYCLE_TERMS = ("cascade", "log")

# Farben eines verbotenen Zyklus: "found" = nur die Farbe, in der er gefunden wurde;
# "all" = dieselbe Schleife zusaetzlich in jeder anderen Farbe (nur Edge-Encoding,
# Test; Ergebnisse unter <Ergebnisordner>_allcolors).
CYCLE_COLORS = ("found", "all")

# Hoechstens 10 Iterationen pro Run (Hauptlauf: 5), Iteration 1 inklusive.
CEGAR_MAX_ITER = 10

# QA nur bei dieser Annealing-Zeit (die beste Zeit pro Read im Hauptlauf).
QA_ANNEALING_TIME_US = 400

# SA-Temperatur: in beiden Zweigen fest der
# Standard-beta_range des Basis-QUBOs. Der erste Lauf (2026-10-19_15-19-14)
# nutzte den automatischen Verlauf, den die Zyklus-Terme im CEGAR-Zweig
# verschoben (heisses beta im Median x0.90).
SA_BETA_RANGE = "base"

# Iterationsregel: "fixed" = beide Zweige laufen in jedem Run immer alle
# Iterationen 2..CEGAR_MAX_ITER, ohne Abbruch bei einer Loesung oder ohne neuen
# Zyklus (gleiches Budget; ausgewertet wird die erste geloeste Iteration).
# Die Laeufe bis 2026-11-14 nutzten "with_cegar": cegar endete bei Loesung, nach
# max_iter oder nach zwei Iterationen ohne neuen Zyklus, die Kontrolle bei ihrer
# Loesung und zusaetzlich, sobald cegar endete. Das bevorzugte cegar beim
# Vergleich der geloesten Runs.
ITERATION_RULE = "fixed"

# Status des Basis-Runs, der weiterlaeuft (gescheitert, kein Read bei E_min).
BASE_FAILED_STATUS = "no_ground_state"

CEGAR_STATUSES = ("solved", "no_cycle", "no_new_cycle", "exhausted",
                  "reembed_failed")
CONTROL_STATUSES = ("solved", "unsolved")
RUN_STATUSES = ("done", "no_trigger", "error")

def results_dir(mode, cycle_term="cascade", cycle_colors="found"):
    """Ergebnisordner: results/cycle_static_local (Kaskade) bzw. cycle_static_log
    (log-Term), mit Suffix _allcolors fuer cycle_colors "all" und _smoke/_mock
    fuer die Testmodi."""
    name = "cycle_static_log" if cycle_term == "log" else "cycle_static_local"
    if cycle_colors == "all":
        name += "_allcolors"
    return ROOT / "results" / (name if mode == "main" else f"{name}_{mode}")
