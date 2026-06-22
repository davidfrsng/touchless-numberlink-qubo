"""plot_degree_vs_maxchain - mittlere degree-Verstoesse vs. max_chain (cell + edge).

Scatter ueber ALLE Instanzen aus einem cell_vs_edge_qa-Lauf: x = max. Kettenlaenge
des Embeddings, y = mittlere degree-Verstoesse pro Run (= endpoint + degree, der
H_deg-Constraint). cell + edge als zwei Serien, je lineare Regression + Pearson-r.
Zeigt: die Verstoesse steigen mit max_chain - encoding-unabhaengig. OHNE Titel.

Aufruf: python plot_degree_vs_maxchain.py [results/cell_vs_edge_qa/merged_54plus12]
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
ENC_COLORS = {"cell": "#d62728", "edge": "#1f77b4"}
ENC_MARKERS = {"cell": "o", "edge": "s"}


def _pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sx = sum((x - mx) ** 2 for x in xs) ** 0.5
    sy = sum((y - my) ** 2 for y in ys) ** 0.5
    if sx == 0 or sy == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def _fit(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return None
    a = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
    return a, my - a * mx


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

    fig, ax = plt.subplots(figsize=(6.5, 5))
    for i, e in enumerate(encs):
        pts = []
        for per in res.values():
            b = per.get(e)
            if not b or b.get("embedding_failed"):
                continue
            mc = b["embedding"]["max_chain_length"]
            degv = statistics.mean(
                r["violation_categories"].get("endpoint", 0)
                + r["violation_categories"].get("degree", 0)
                for r in b["per_run"])
            pts.append((mc, degv))
        if not pts:
            continue
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        r = _pearson(xs, ys)
        lab = f"{e}" + (f"  (r={r:.2f}, n={len(xs)})" if r is not None else "")
        # kleiner deterministischer x-Jitter pro Encoding (nur Darstellung)
        jit = (i - 0.5) * 0.12
        ax.scatter([x + jit for x in xs], ys, color=ENC_COLORS[e],
                   marker=ENC_MARKERS[e], s=42, edgecolor="black",
                   linewidth=0.4, alpha=0.85, label=lab)
        fit = _fit(xs, ys)
        if fit:
            a, b0 = fit
            xr = [min(xs), max(xs)]
            ax.plot(xr, [a * x + b0 for x in xr], color=ENC_COLORS[e],
                    linewidth=1.4, linestyle="--", alpha=0.8)
    ax.set_xlabel("max chain length")
    ax.set_ylabel("mean degree violations per run")
    ax.set_ylim(bottom=0)
    ax.grid(True, linestyle=":", linewidth=0.6, alpha=0.6)
    ax.legend(title="encoding", frameon=True)
    fig.tight_layout()

    fname = "degree_vs_maxchain.png"
    fig.savefig(run / fname, dpi=160, facecolor="white")
    print(f"Plot: {run / fname}")
    try:
        PICTURES_DIR.mkdir(parents=True, exist_ok=True)
        fig.savefig(PICTURES_DIR / fname, dpi=160, facecolor="white")
        print(f"Plot: {PICTURES_DIR / fname}")
    except Exception as e:
        print(f"  [!] pictures/ fehlgeschlagen: {e}")
    plt.close(fig)


if __name__ == "__main__":
    main()
