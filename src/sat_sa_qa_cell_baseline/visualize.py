"""Plot-Funktion fuer das sat_sa_qa_cell_baseline-Experiment.

Speichert ZWEI einzelne Bilder im zentralen weissen Flow-Free-Theme (ohne
Titel - die Beschriftung erfolgt in LaTeX): die Aufgabe (nur Endpunkte) und
die geloeste Instanz. Nutzt draw_instance aus src/visualize.py; erwartet src
auf sys.path (vom aufrufenden run.py gesetzt).
"""
from pathlib import Path

from visualize import draw_instance


def save_instance_images(inst, solution, out_dir, size):
    """Speichert <size>_instance.png (nur Endpunkte) und
    <size>_instance_solved.png (geloest), je als eigenstaendiges Bild ohne
    Titel. Gibt (pfad_instanz, pfad_geloest) zurueck."""
    out_dir = Path(out_dir)
    p_inst = out_dir / f"{size}_instance.png"
    p_solved = out_dir / f"{size}_instance_solved.png"
    # title="" -> kein sichtbarer Titel (Beschriftung kommt in LaTeX).
    draw_instance(inst, solution=None, title="", save=True, show=False,
                  out_path=str(p_inst))
    draw_instance(inst, solution=solution, title="", save=True, show=False,
                  out_path=str(p_solved))
    return p_inst, p_solved
