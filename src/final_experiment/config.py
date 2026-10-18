"""Alle festen (DECIDED) Parameter des finalen Experiments an einer Stelle.

Quelle: experiments/final_experiment/README.md. Aenderungen hier nur, wenn die
Spezifikation geaendert wurde.
"""
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

SOLVER_NAME = "Advantage2_system1"
ENCODINGS = ("cell", "edge")
ARMS = ("sa_cell", "sa_edge", "qa_cell", "qa_edge")

# Abschnitt 6: Thesis-Tuning, anneal bewusst 400 us fuer beide Encodings.
PARAMS = {
    "cell": {"A": 2.0, "B": 1.0, "M": 4.0, "cs_prefactor": 1.2},
    "edge": {"A": 1.0, "B": 1.0, "M": 0.0, "cs_prefactor": 1.6},
}


def cycle_penalty(encoding):
    """P = A; die Kaskade nutzt intern M_ros = 2P (add_cycle_penalty)."""
    return PARAMS[encoding]["A"]


# Annealing-Zeit als Faktor (entschieden 2026-10-18, ersetzt den festen Wert
# 400 us): jede QA-Konfiguration laeuft mit jeder dieser Zeiten.
ANNEALING_TIMES_US = [20, 50, 100, 200, 400]
# Reads erhoeht (entschieden 2026-10-18) fuer eine genauere p_gs-Schaetzung auf
# harten Instanzen; die getunten Einstellungen pro Read bleiben unveraendert
# (Thesis: QA 250, SA 31).
QA_NUM_READS = 1000
SA_NUM_READS = 100
SA_NUM_SWEEPS = 32000
CEGAR_MAX_ITER = 5
GS_EPS = 1e-6

NUM_RUNS = 10
SMOKE_NUM_RUNS = 1

# Abschnitt 10: Seeds
SA_SEED_BASE = 42
SEED_ITER_STRIDE = 1000


def sa_seed(run_index, iteration):
    return SA_SEED_BASE + run_index + SEED_ITER_STRIDE * (iteration - 1)


# Abschnitt 9: Embedding
EMBED_SEEDS = [0, 1, 2, 3, 4]
EMBED_TRIES = 20
EMBED_PATIENCE = 30
EMBED_TIMEOUT_S = 100

# Abschnitt 16: Fehlerbehandlung QA
QA_RETRIES = 4
QA_BACKOFF_S = 10.0

# Abschnitt 11: Budget. Paper-Phase (OPEN-10, entschieden 2026-10-18): 50 h,
# gueltig nur bis einschliesslich 31.10.2026 (Ende des D-Wave-Vertrags).
BUDGET_SAFETY = 1.5
QPU_BUDGET_S = 50 * 3600
QPU_BUDGET_VALID_UNTIL = "2026-10-31"
PAPER_BUDGET_FILE = ROOT / "results" / "qpu_budget_paper.json"

# Abschnitt 4.1: Ausschlussliste (Pfade relativ zum Repo-Root)
EXCLUDE = {
    "data/4x4/normal/v1.py": "self-created proof-of-concept baseline",
    "data/5x5/normal/v20.py": "self-created, degenerate (relaxation counterexample)",
    "data/6x5/normal/v1.py": "self-created cycle demonstration",
    "data/6x6/normal/v1.py": "self-created, infeasible on purpose",
    "data/5x5/normal/v6.py": "duplicate of 5x5/normal/v5.py",
    "data/6x7/normal/v5.py": "duplicate of 6x7/normal/v4.py",
    "data/7x7/normal/v3.py": "duplicate of 7x7/normal/v2.py",
    "data/8x8/normal/v2.py": "duplicate of 8x8/normal/v1.py",
}
SELF_CREATED = {"data/4x4/normal/v1.py", "data/5x5/normal/v20.py",
                "data/6x5/normal/v1.py", "data/6x6/normal/v1.py"}
EXCLUDED_CATEGORIES = ("keine_loesung", "mehrere_loesungen", "with_cycle",
                       "reserve")

# Abschnitt 13: Smoke-Test
SMOKE_INSTANCES = [
    "data/4x4/normal/v1.py",
    "data/5x5/normal/v1.py",
    "data/5x5/normal/v2.py",
    "data/6x6/normal/v3.py",
    "data/6x6/normal/v4.py",
]

# Instanz fuer den Zyklus-Term-Test im Preflight (Check 7): hat in beiden
# Encodings Grundzustaende mit Zyklus.
CYCLE_TEST_INSTANCE = "data/6x5/normal/v1.py"

# Abschnitt 10.5: Strata fuer die QA-Reihenfolge (Raender wie die Tabelle in
# Abschnitt 4.1: L < 4.5, 4.5-6, 6-8, >= 8).
L_STRATA = [(0.0, 4.5), (4.5, 6.0), (6.0, 8.0), (8.0, math.inf)]

# Grenze der SAT-Grundzustandsaufzaehlung pro (Instanz, Encoding)
CENSUS_CAP = 1000

MANIFEST_PATH = ROOT / "data" / "benchmark_v1.json"
RESULTS_DIRS = {
    "main": ROOT / "results" / "final_experiment",
    "smoke": ROOT / "results" / "final_experiment_smoke",
    "mock": ROOT / "results" / "final_experiment_mock",
}

PACKAGES = ("dwave-ocean-sdk", "dimod", "dwave-system", "dwave-samplers",
            "dwave-cloud-client", "minorminer", "python-sat", "networkx",
            "numpy", "scipy", "flask")

STATUSES = ("solved", "no_ground_state", "ground_state_invalid_no_cycle",
            "cegar_exhausted", "not_embeddable", "error")
