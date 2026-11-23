"""Quellen und Ausgabe des Datensatzes."""
from final_experiment.config import ROOT

RESULTS = ROOT / "results"

# Hauptlauf des finalen Experiments (Basis aller Zyklus-Laeufe)
BASE_RUN = "final_experiment/2026-10-18_17-59-00"

# Zyklus-Laeufe im Datensatz: Run-Verzeichnis -> (Experiment-Ordner unter results/,
# Arme, die daraus gelesen werden). Nur SA, Iterationsregel "fixed" (beide Zweige immer
# alle Iterationen). Die Variante (Spalte cycle_variant) folgt aus der config.json des
# Laufs: "cascade" (cycle_static_local, im Paper), "log" (cycle_static_log) und
# "log_allcolors" (cycle_static_log_allcolors, nur edge). Pro Variante kommt ein Arm aus
# genau einem Lauf. Der einzige QA-Lauf (cycle_static_local/2026-10-19_15-19-14) nutzte
# noch eine fruehere Regel und ist nicht enthalten; ein neuer QA-Lauf war ohne
# QPU-Budget nicht moeglich.
CYCLE_RUNS = {
    "2026-11-14_16-03-10_job228753": ("cycle_static_local", ("sa_cell",)),
    "2026-11-14_16-03-10_job228754": ("cycle_static_local", ("sa_edge",)),
    "2026-11-15_13-03-57_job228885": ("cycle_static_log", ("sa_cell",)),
    "2026-11-15_13-07-26_job228884": ("cycle_static_log", ("sa_edge",)),
    "2026-11-15_17-46-32_job228942": ("cycle_static_log_allcolors", ("sa_edge",)),
}
PAPER_VARIANT = "cascade"          # primary = True nur fuer diese Variante (Paper)
VARIANTS = ("cascade", "log", "log_allcolors")


def cycle_dir(cr):
    """Experiment-Ordner eines Zyklus-Laufs unter results/."""
    return CYCLE_RUNS[cr][0]


def cycle_arms(cr):
    """Arme, die aus einem Zyklus-Lauf gelesen werden."""
    return CYCLE_RUNS[cr][1]


def variant_of(cfg):
    """Variante eines Zyklus-Laufs aus seiner config.json."""
    term = cfg.get("cycle_term", "cascade")
    return term + ("_allcolors" if cfg.get("cycle_colors", "found") == "all" else "")


ARMS = ("sa_cell", "sa_edge", "qa_cell", "qa_edge")
BASE = "base"          # cycle_run und branch der Zeilen aus dem Hauptlauf
BRANCHES = ("cegar", "control")

OUT_DIRS = {"main": RESULTS / "dataset", "test": RESULTS / "dataset_test"}

# Dateien eines Run-Verzeichnisses, die NICHT nach meta/ kopiert werden
# (Inhalt steckt vollstaendig in den Tabellen)
META_SKIP_DIRS = ("raw",)
