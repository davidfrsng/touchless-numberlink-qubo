"""plot_aux_vs_degree - Beweis-Plot: degree-Verstoesse bleiben hoch, Aux-Breaks
bleiben (nahe) null - beides anneal-unabhaengig (cell). Zeigt: der Restfehler
sitzt im Grad-Constraint, NICHT in den Rosenberg-Aux (kein Aux-Cheating).

Kombiniert zwei gleich konfigurierte cell-Laeufe (gleiche Instanz/Params):
  - anneal_time_sweep/v19_*   -> mittlere (endpoint+degree)-Verstoesse pro Run
  - anneal_time_sweep/aux_v19_*-> mittlere Rosenberg-Aux-Breaks pro Run
gegen die Annealing-Zeit. Optional success_rate auf zweiter y-Achse. OHNE Titel.

Aufruf: python plot_aux_vs_degree.py
"""
import sys
import glob
import json
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
SRC = ROOT / "src"
PICTURES_DIR = (ROOT.parent / "bachelor_thesis" / "mdsg_latex_10062012" /
                "text" / "pictures")


def _latest(pattern):
    hits = sorted(glob.glob(str(ROOT / "results" / pattern)))
    return Path(hits[-1]) if hits else None


def main():
    sweep = _latest("anneal_time_sweep/v19_*")
    aux = _latest("anneal_time_sweep/aux_v19_*")
    if not sweep or not aux:
        print("[X] anneal_time_sweep/v19_* oder aux_v19_* fehlt.")
        sys.exit(1)
    sd = json.loads((sweep / "summary.json").read_text(encoding="utf-8"))
    ad = json.loads((aux / "summary.json").read_text(encoding="utf-8"))

    # degree (= endpoint+degree) je Anneal-Zeit + Encoding aus dem normalen Sweep
    def deg_of(enc):
        out = {}
        for p in sd["results"].get(enc, {}).get("sweep", []):
            out[p["annealing_time_us"]] = statistics.mean(
                r["violation_categories"].get("endpoint", 0)
                + r["violation_categories"].get("degree", 0)
                for r in p["per_run"])
        return out
    deg_cell, deg_edge = deg_of("cell"), deg_of("edge")
    # aux-breaks je Anneal-Zeit (cell aus dem Aux-Sweep; edge ≡ 0, kein Rosenberg)
    aux_cell = {p["annealing_time_us"]: p["mean_aux_breaks"]
                for p in ad["results"]["cell"]["sweep"]}

    xs = sorted(set(deg_cell) & set(aux_cell) & set(deg_edge))

    sys.path.insert(0, str(SRC))
    try:
        import theme
        theme.apply()
    except Exception:
        pass
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    DEG, AUX = "#9467bd", "#d62728"
    ST = {"cell": dict(linestyle="-", marker="o", fillstyle="full"),
          "edge": dict(linestyle="--", marker="s", fillstyle="none")}
    fig, ax = plt.subplots(figsize=(7, 4.8))
    ax.plot(xs, [deg_cell[a] for a in xs], color=DEG, linewidth=1.8,
            markersize=6, markeredgecolor=DEG, markeredgewidth=1.0, **ST["cell"])
    ax.plot(xs, [deg_edge[a] for a in xs], color=DEG, linewidth=1.8,
            markersize=6, markeredgecolor=DEG, markeredgewidth=1.0, **ST["edge"])
    ax.plot(xs, [aux_cell[a] for a in xs], color=AUX, linewidth=1.8,
            markersize=6, markeredgecolor=AUX, markeredgewidth=1.0, **ST["cell"])
    ax.plot(xs, [0] * len(xs), color=AUX, linewidth=1.8, markersize=6,
            markeredgecolor=AUX, markeredgewidth=1.0, **ST["edge"])
    ax.set_xscale("log")
    ax.set_xlabel("annealing time [us]")
    ax.set_ylabel("mean count per run")
    ax.set_ylim(bottom=-0.2)
    ax.grid(True, which="both", linestyle=":", linewidth=0.6, alpha=0.6)
    metric_h = [Line2D([0], [0], color=DEG, linewidth=2, label="degree violations"),
                Line2D([0], [0], color=AUX, linewidth=2, label="aux-breaks")]
    enc_h = [Line2D([0], [0], color="black", label=e, **ST[e])
             for e in ("cell", "edge")]
    leg = ax.legend(handles=metric_h, title="metric", loc="upper left",
                    frameon=True, fontsize=9)
    ax.add_artist(leg)
    ax.legend(handles=enc_h, title="encoding", loc="center left", frameon=True,
              fontsize=9)
    fig.tight_layout()

    fname = "aux_vs_degree_v19.png"
    fig.savefig(aux / fname, dpi=160, facecolor="white")
    print(f"Plot: {aux / fname}")
    try:
        PICTURES_DIR.mkdir(parents=True, exist_ok=True)
        fig.savefig(PICTURES_DIR / fname, dpi=160, facecolor="white")
        print(f"Plot: {PICTURES_DIR / fname}")
    except Exception as e:
        print(f"  [!] pictures/ fehlgeschlagen: {e}")
    plt.close(fig)


if __name__ == "__main__":
    main()
