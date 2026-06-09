"""Instance-Creator-Experiment: oeffnet eine UI zum manuellen Erstellen neuer
Flow-Free-Instanzen.

Gittergroesse + Farbanzahl waehlen, Endpunkte per Klick setzen (Linksklick =
aktive Farbe, Rechtsklick = Zelle leeren), Speichern legt die Instanz im
data/-Standardformat ab: data/WxH/<kategorie>/<version>.py - identisch zu den
bestehenden Instanzen, also direkt von load_instance/solve_sat/build_qubo
nutzbar. Beim Speichern prueft der SAT-Solver optional die Loesbarkeit.

Aufruf:
  python run.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC / "instance_creator"))
sys.path.insert(0, str(SRC / "sat"))

from editor import launch  # noqa: E402


if __name__ == "__main__":
    launch()
