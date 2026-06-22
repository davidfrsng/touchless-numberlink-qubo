"""plot_success_profile - Erfolgsraten-Profil cell vs edge (monoton, kein Zickzack).

Statt einer gemeinsamen Instanz-Ordnung (-> kreuzende Linien) wird JEDES Encoding
FUER SICH absteigend nach Erfolg sortiert -> zwei monotone Kurven. Liest sich als
"Anteil der Instanzen, die je Encoding mit Erfolg >= y geloest werden". Ersetzt
success_rate_vs_instance(.png/_sq.png). OHNE Titel.

Aufruf: python plot_success_profile.py [results/cell_vs_edge_qa/merged_54plus12]
"""
import sys
import glob
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
SRC = ROOT / "src"
PICTURES_DIR = (ROOT.parent / "bachelor_thesis" / "mdsg_latex_10062012" /
                "text" / "pictures")
ENC_COLORS = {"cell": "#d62728", "edge": "#1f77b4"}
ENC_MARKERS = {"cell": "o", "edge": "s"}


def _save(fig, run, fname):
    fig.savefig(run / fname, dpi=160, facecolor="white")
    print(f"Plot: {run / fname}")
    try:
        PICTURES_DIR.mkdir(parents=True, exist_ok=True)
        fig.savefig(PICTURES_DIR / fname, dpi=160, facecolor="white")
        print(f"Plot: {PICTURES_DIR / fname}")
    except Exception as e:
        print(f"  [!] pictures/: {e}")


def main():
    run = (Path(sys.argv[1]) if len(sys.argv) > 1
           else Path(sorted(glob.glob(str(ROOT / "results" / "cell_vs_edge_qa"
                                          / "*")))[-1]))
    d = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    res = d["results"]
    encs = d.get("metadata", {}).get("encodings", ["cell", "edge"])

    sys.path.insert(0, str(SRC))
    try:
        import theme
        theme.apply()
    except Exception:
        pass
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # success-Profil (absteigend, alle Instanzen) + TTS-Profil (aufsteigend,
    # nur Instanzen mit definierter TTS = success>0)
    succ, tts = {}, {}
    for e in encs:
        sv, tv = [], []
        for per in res.values():
            b = per.get(e)
            if not b or b.get("embedding_failed"):
                continue
            sv.append(b["aggregate"]["success_rate"])
            t = b["aggregate"]["tts_99_to_solution_qpu_seconds"]
            if t is not None:
                tv.append(t)
        succ[e] = sorted(sv, reverse=True)
        tts[e] = sorted(tv)

    def make_success(figsize, fname):
        fig, ax = plt.subplots(figsize=figsize)
        for e in encs:
            ys = succ[e]
            n_solved = sum(1 for v in ys if v > 0)
            n_perfect = sum(1 for v in ys if v >= 0.999)
            ax.plot(range(1, len(ys) + 1), ys, marker=ENC_MARKERS[e],
                    color=ENC_COLORS[e], linewidth=1.7, markersize=4,
                    markeredgecolor="black", markeredgewidth=0.3,
                    drawstyle="steps-post",
                    label=f"{e}  ({n_perfect}×100%, {n_solved} solved)")
        ax.set_xlabel("instances (ranked by success rate, per encoding)")
        ax.set_ylabel("success rate")
        ax.set_ylim(-0.03, 1.03)
        ax.set_xlim(0.5, max(len(succ[e]) for e in encs) + 0.5)
        ax.grid(True, linestyle=":", linewidth=0.6, alpha=0.6)
        ax.legend(title="encoding", frameon=True)
        fig.tight_layout()
        _save(fig, run, fname)
        plt.close(fig)

    def make_tts(figsize, fname):
        fig, ax = plt.subplots(figsize=figsize)
        for e in encs:
            ys = tts[e]
            ax.plot(range(1, len(ys) + 1), ys, marker=ENC_MARKERS[e],
                    color=ENC_COLORS[e], linewidth=1.7, markersize=4,
                    markeredgecolor="black", markeredgewidth=0.3,
                    label=f"{e}  ({len(ys)} solved)")
        ax.set_yscale("log")
        ax.set_xlabel("solved instances (ranked by TTS, per encoding)")
        ax.set_ylabel("TTS$_{99}$ (QPU) [s]")
        ax.set_xlim(0.5, max(len(tts[e]) for e in encs) + 0.5)
        ax.grid(True, which="both", linestyle=":", linewidth=0.6, alpha=0.6)
        ax.legend(title="encoding", frameon=True)
        fig.tight_layout()
        _save(fig, run, fname)
        plt.close(fig)

    make_success((5.5, 5.5), "success_rate_vs_instance_sq.png")
    make_success((9, 5), "success_rate_vs_instance.png")
    make_tts((5.5, 5.5), "tts_vs_instance_sq.png")
    make_tts((9, 5), "tts_vs_instance.png")


if __name__ == "__main__":
    main()
