"""plot_violations_by_instance - Verstoesse pro Kategorie ueber ALLE Instanzen,
sortiert nach Gesamt-Verstoessen (0 QPU, aus einem cell_vs_edge_qa-Lauf).

Liest results/cell_vs_edge_qa/<lauf>/summary.json und zeichnet pro Encoding ein
gestapeltes Balkendiagramm: x = Instanzen (absteigend nach mittleren Gesamt-
Verstoessen/Run sortiert), Stapel = Verstoss-Kategorien (coverage/endpoint/degree/
cycle). OHNE Titel (Beschriftung in LaTeX). Speichert in den Lauf-Ordner UND in
den Thesis-pictures-Ordner.

Aufruf:
  python plot_violations_by_instance.py results/cell_vs_edge_qa/merged_54plus12
  python plot_violations_by_instance.py            # nimmt den neuesten Lauf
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

VIOL_CATS = ["coverage", "endpoint", "degree", "cycle"]   # other = immer 0
CAT_COLORS = {"coverage": "#2ca02c", "endpoint": "#ff7f0e",
              "degree": "#9467bd", "cycle": "#8c564b"}


def _latest_run():
    runs = sorted(glob.glob(str(ROOT / "results" / "cell_vs_edge_qa" / "*")))
    return Path(runs[-1]) if runs else None


def _display_name(name, per):
    """Einheitlicher Anzeigename <W>x<H>_<version>. Die Extra-Lauf-Instanzen
    sind nur mit dem nackten Stem (z.B. 'v11') gemergt -> Groesse aus den
    instance-Metadaten voranstellen, falls noch kein 'AxB_'-Praefix da ist."""
    if "x" in name.split("_")[0]:
        return name
    inst = per.get("instance", {})
    w, h = inst.get("grid_width"), inst.get("grid_height")
    return f"{w}x{h}_{name}" if w and h else name


def _mean_cats(block):
    """Mittlere Verstoesse pro Kategorie ueber alle Runs einer (Instanz,Encoding)."""
    runs = block.get("per_run") or []
    if not runs:
        return {c: 0.0 for c in VIOL_CATS}
    return {c: statistics.mean(r["violation_categories"].get(c, 0) for r in runs)
            for c in VIOL_CATS}


def _save(fig, run_dir, fname):
    out = run_dir / fname
    fig.savefig(out, dpi=160, facecolor="white")
    print(f"Plot: {out}")
    try:
        PICTURES_DIR.mkdir(parents=True, exist_ok=True)
        fig.savefig(PICTURES_DIR / fname, dpi=160, facecolor="white")
        print(f"Plot: {PICTURES_DIR / fname}")
    except Exception as e:
        print(f"  [!] Kopie in pictures/ fehlgeschlagen: {e}")


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else _latest_run()
    if run_dir is None or not (run_dir / "summary.json").exists():
        print("[X] kein summary.json gefunden.")
        sys.exit(1)
    d = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    res = d["results"]
    encodings = d.get("metadata", {}).get("encodings", ["cell", "edge"])

    sys.path.insert(0, str(SRC))
    try:
        import theme
        theme.apply()
    except Exception:
        pass
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    fig, axes = plt.subplots(len(encodings), 1,
                             figsize=(16, 4.2 * len(encodings)), squeeze=False)
    for row, enc in enumerate(encodings):
        ax = axes[row][0]
        # mittlere Verstoesse je Kategorie pro Instanz fuer dieses Encoding
        data = []
        for name, per in res.items():
            blk = per.get(enc)
            if not blk or blk.get("embedding_failed"):
                continue
            m = _mean_cats(blk)
            data.append((_display_name(name, per), m, sum(m.values())))
        data.sort(key=lambda t: t[2], reverse=True)   # nach Gesamt absteigend

        names = [t[0] for t in data]
        xs = range(len(names))
        bottom = [0.0] * len(names)
        for cat in VIOL_CATS:
            ys = [t[1][cat] for t in data]
            ax.bar(xs, ys, bottom=bottom, color=CAT_COLORS[cat],
                   width=0.85, edgecolor="black", linewidth=0.2)
            bottom = [b + y for b, y in zip(bottom, ys)]

        ax.set_xticks(list(xs))
        ax.set_xticklabels(names, rotation=90, fontsize=6)
        ax.set_ylabel("mean violations per run")
        ax.set_xlim(-0.6, len(names) - 0.4)
        ax.margins(x=0)
        ax.grid(True, axis="y", linestyle=":", linewidth=0.6, alpha=0.6)
        # Encoding-Label in der Ecke (kein Titel)
        ax.text(0.995, 0.95, enc, transform=ax.transAxes, ha="right",
                va="top", fontsize=12, fontweight="bold",
                bbox=dict(boxstyle="round", fc="white", ec="0.6"))
        if row == 0:
            handles = [Patch(facecolor=CAT_COLORS[c], edgecolor="black",
                             linewidth=0.2, label=c) for c in VIOL_CATS]
            ax.legend(handles=handles, title="violation", loc="upper center",
                      ncol=4, frameon=True)
    fig.tight_layout()
    _save(fig, run_dir, "violations_by_instance.png")
    plt.close(fig)

    # --- 2. GESAMT-Verstoesse vs Instanz, cell + edge als verbundene Linien ---
    # Gemeinsame x-Ordnung: sortiert nach kombinierten Gesamt-Verstoessen
    # (cell+edge), absteigend -> beide Linien laufen grob monoton.
    ENC_COLORS = {"cell": "#d62728", "edge": "#1f77b4"}
    ENC_MARKERS = {"cell": "o", "edge": "s"}
    totals = {}
    for name, per in res.items():
        per_enc = {}
        for enc in encodings:
            blk = per.get(enc)
            if blk and not blk.get("embedding_failed"):
                per_enc[enc] = sum(_mean_cats(blk).values())
        if per_enc:
            totals[name] = per_enc
    order = sorted(totals, key=lambda n: sum(totals[n].values()), reverse=True)
    labels = [_display_name(n, res[n]) for n in order]

    fig, ax = plt.subplots(figsize=(16, 5))
    xs = range(len(order))
    for enc in encodings:
        ys = [totals[n].get(enc, float("nan")) for n in order]
        ax.plot(xs, ys, marker=ENC_MARKERS[enc], color=ENC_COLORS[enc],
                label=enc, linewidth=1.6, markersize=4,
                markeredgecolor="black", markeredgewidth=0.3)
    ax.set_xticks(list(xs))
    ax.set_xticklabels(labels, rotation=90, fontsize=6)
    ax.set_ylabel("mean total violations per run")
    ax.set_xlim(-0.6, len(order) - 0.4)
    ax.set_ylim(bottom=0)
    ax.grid(True, axis="y", linestyle=":", linewidth=0.6, alpha=0.6)
    ax.legend(title="encoding", frameon=True)
    fig.tight_layout()
    _save(fig, run_dir, "violations_total_by_instance.png")
    plt.close(fig)


if __name__ == "__main__":
    main()
