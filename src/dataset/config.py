"""Quellen und Ausgabe des Datensatzes."""
from final_experiment.config import ROOT

RESULTS = ROOT / "results"

# Hauptlauf des finalen Experiments (Basis aller Zyklus-Laeufe)
BASE_RUN = "final_experiment/2026-10-18_17-59-00"

# Alle echten Laeufe von cycle_static_local -> Arme, fuer die der Lauf laut
# experiments/cycle_static_local/README.md der gueltige ("primaere") ist.
# Der erste Lauf ist fuer SA nicht primaer (Temperatur aus dem CEGAR-QUBO),
# bleibt aber vollstaendig im Datensatz.
CYCLE_RUNS = {
    "2026-10-19_15-19-14": ("qa_cell", "qa_edge"),
    "2026-10-20_13-38-17_job224682": ("sa_cell",),
    "2026-10-20_13-38-17_job224683": ("sa_edge",),
}
CYCLE_DIR = "cycle_static_local"

ARMS = ("sa_cell", "sa_edge", "qa_cell", "qa_edge")
BASE = "base"          # cycle_run und branch der Zeilen aus dem Hauptlauf
BRANCHES = ("cegar", "control")

OUT_DIRS = {"main": RESULTS / "dataset", "test": RESULTS / "dataset_test"}

# Dateien eines Run-Verzeichnisses, die NICHT nach meta/ kopiert werden
# (Inhalt steckt vollstaendig in den Tabellen)
META_SKIP_DIRS = ("raw",)
