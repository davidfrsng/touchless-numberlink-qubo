"""plot_embeddability - Embeddbarkeit cell vs edge ueber den ganzen Instanz-Pool.

Aus instance_audit_cell + instance_audit_edge (offline Zephyr-Embedding, 0 QPU).
Scatter: x = BQM-Variablen (nach Filter, je Encoding), y = max. Kettenlaenge.
Embeddbare Instanzen als Punkte; NICHT embeddbare in einem schraffierten Band oben
(max_chain undefiniert). Zeigt: edge liegt links-unten (weniger Vars, kuerzere
Ketten) und stoesst erst bei groesserem BQM an die Embeddbarkeits-Wand -> edge
embeddet mehr/groesser. OHNE Titel.

Aufruf: python plot_embeddability.py [cell_audit.json] [edge_audit.json]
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


def _latest_audit(enc):
    hits = sorted(glob.glob(str(ROOT / "results" / f"instance_audit_{enc}" / "*"
                            / "audit.json")))
    return Path(hits[-1]) if hits else None


def _save(fig, fname):
    out = ROOT / "results" / "cell_vs_edge_qa"
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / fname, dpi=160, facecolor="white")
    print(f"Plot: {out / fname}")
    try:
        PICTURES_DIR.mkdir(parents=True, exist_ok=True)
        fig.savefig(PICTURES_DIR / fname, dpi=160, facecolor="white")
        print(f"Plot: {PICTURES_DIR / fname}")
    except Exception as e:
        print(f"  [!] pictures/: {e}")


def main():
    cp = Path(sys.argv[1]) if len(sys.argv) > 1 else _latest_audit("cell")
    ep = Path(sys.argv[2]) if len(sys.argv) > 2 else _latest_audit("edge")
    if not cp or not ep:
        print("[X] Audit-Dateien fehlen (instance_audit_cell/edge).")
        sys.exit(1)
    rows = {"cell": json.loads(cp.read_text(encoding="utf-8"))["instances"],
            "edge": json.loads(ep.read_text(encoding="utf-8"))["instances"]}

    sys.path.insert(0, str(SRC))
    try:
        import theme
        theme.apply()
    except Exception:
        pass
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # max. embeddbare max_chain (fuer das "nicht embeddbar"-Band)
    mc_all = [r["max_chain"] for e in rows for r in rows[e]
              if r["max_chain"] is not None]
    cap = max(mc_all) + 2
    band = max(mc_all) + 1

    def draw(figsize, fname):
        fig, ax = plt.subplots(figsize=figsize)
        ax.axhspan(band - 0.5, cap + 0.5, color="0.85", alpha=0.6, zorder=0)
        ax.axhline(band - 0.5, color="0.5", linewidth=0.8, linestyle="--")
        for e in ("cell", "edge"):
            emb_x, emb_y, ne_x = [], [], []
            n_emb = n_tot = 0
            for r in rows[e]:
                n_tot += 1
                if r["max_chain"] is not None:
                    emb_x.append(r["bqm_vars"])
                    emb_y.append(r["max_chain"])
                    n_emb += 1
                else:
                    ne_x.append(r["bqm_vars"])
            ax.scatter(emb_x, emb_y, color=ENC_COLORS[e], marker=ENC_MARKERS[e],
                       s=34, edgecolor="black", linewidth=0.3, alpha=0.8,
                       label=f"{e}  ({n_emb}/{n_tot} embeddable)")
            ax.scatter(ne_x, [band] * len(ne_x), color=ENC_COLORS[e],
                       marker="x", s=40, linewidth=1.3, zorder=3)
        ax.text(0.5, band, "not embeddable (no chain)", transform=ax.transData
                if False else ax.get_yaxis_transform(), ha="center",
                va="center", fontsize=9, color="0.35")
        ax.set_xscale("log")
        ax.set_xlabel("BQM variables (after filtering)")
        ax.set_ylabel("max chain length")
        ax.set_ylim(0, cap + 0.5)
        ax.grid(True, which="both", linestyle=":", linewidth=0.6, alpha=0.6)
        ax.legend(title="encoding", frameon=True, loc="lower right")
        fig.tight_layout()
        _save(fig, fname)
        plt.close(fig)

    draw((5.5, 5.5), "embeddability_sq.png")
    draw((7, 5), "embeddability.png")


if __name__ == "__main__":
    main()
