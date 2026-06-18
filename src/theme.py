"""Zentrales helles (weisses) Plot-Theme fuer die Bachelorarbeit.

Eine EINZIGE Quelle fuer Hintergrund-/Text-/Instanz-Farben, damit alle
Visualizer (Instanz-Zeichnungen und Vergleichs-Plots) einheitlich weiss
und drucktauglich aussehen.

- apply()          setzt die globalen matplotlib-rcParams (weisser Hintergrund,
                   schwarzer Text). Wird von den Visualizern beim Import gerufen.
- die INSTANCE_*-Konstanten + draw_cell_frame() steuern das Flow-Free-Gitter.
"""
import matplotlib as mpl
import matplotlib.patches as patches

# --- globale Figur-/Achsen-Farben -----------------------------------------
FIG_BG = "white"
AXES_BG = "white"
TEXT_COLOR = "black"

# --- Instanz-Zeichnung (Flow-Free-Gitter) ---------------------------------
EMPTY_CELL = "#f0f0f0"     # leere Zelle: helles Grau
CELL_EDGE = "#cccccc"      # dezente Gitterlinien
FRAME_COLOR = "black"      # schwarzer Rahmen um die ganze Instanz
FRAME_WIDTH = 1.6
GRID_LINE_WIDTH = 1.0      # Gitterlinien-Staerke
ENDPOINT_EDGE = "none"     # KEIN Rand um Endpunkt-Kreise
ENDPOINT_EDGE_WIDTH = 0.0
ENDPOINT_RADIUS = 0.36     # Radius der Endpunkt-Kreise (in Zell-Einheiten)
PATH_WIDTH_PT = 26         # Dicke der Flow-Pfad-Linie (Punkte; etwas duenner
                           # als der Endpunkt-Durchmesser)
CELL_TINT_ALPHA = 0.28     # Transparenz der Farb-Toenung belegter Zellen


def apply():
    """Globale matplotlib-Defaults auf das weisse BA-Theme setzen."""
    mpl.rcParams.update({
        "figure.facecolor": FIG_BG,
        "axes.facecolor": AXES_BG,
        "savefig.facecolor": FIG_BG,
        "text.color": TEXT_COLOR,
        "axes.labelcolor": TEXT_COLOR,
        "axes.edgecolor": TEXT_COLOR,
        "axes.titlecolor": TEXT_COLOR,
        "xtick.color": TEXT_COLOR,
        "ytick.color": TEXT_COLOR,
    })


def draw_cell_frame(ax, width, height):
    """Schwarzer Rahmen um die ganze Instanz (auf die vorhandene Achse)."""
    ax.add_patch(patches.Rectangle(
        (0, 0), width, height, fill=False,
        edgecolor=FRAME_COLOR, linewidth=FRAME_WIDTH, zorder=6))
