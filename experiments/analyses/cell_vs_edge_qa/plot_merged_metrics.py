"""plot_merged_metrics - 4 Per-Instanz-Vergleichsplots aus einem cell_vs_edge_qa-Lauf.

Liest results/cell_vs_edge_qa/<lauf>/summary.json und zeichnet je eine Metrik ueber
ALLE Instanzen, cell + edge als zwei verbundene Serien, OHNE Titel (Caption in LaTeX):
  success_rate_vs_instance.png   Erfolgsrate, sortiert nach Erfolgsrate (absteigend)
  tts_vs_instance.png            TTS_99(QPU), sortiert nach TTS (aufsteigend)
  max_chain_vs_instance.png      max. Kettenlaenge, sortiert (aufsteigend)
  qubits_vs_instance.png         phys. Qubits, sortiert (aufsteigend)

Sortierung jeweils nach dem Mittel beider Encodings der gezeigten Metrik (eine
gemeinsame x-Ordnung). Speichert in Lauf-Ordner UND Thesis-pictures-Ordner.

Aufruf:
  python plot_merged_metrics.py results/cell_vs_edge_qa/merged_54plus12
  python plot_merged_metrics.py            # neuester Lauf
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


def _latest_run():
    runs = sorted(glob.glob(str(ROOT / "results" / "cell_vs_edge_qa" / "*")))
    return Path(runs[-1]) if runs else None


def _display_name(name, per):
    if "x" in name.split("_")[0]:
        return name
    inst = per.get("instance", {})
    w, h = inst.get("grid_width"), inst.get("grid_height")
    return f"{w}x{h}_{name}" if w and h else name


def _get(blk, *path):
    cur = blk
    for p in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(p)
    return cur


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

    # je Instanz die Metriken beider Encodings einsammeln
    def metric(blk, key):
        if not blk or blk.get("embedding_failed"):
            return None
        if key == "success_rate":
            return _get(blk, "aggregate", "success_rate")
        if key == "tts":
            return _get(blk, "aggregate", "tts_99_to_solution_qpu_seconds")
        if key == "max_chain":
            return _get(blk, "embedding", "max_chain_length")
        if key == "qubits":
            return _get(blk, "embedding", "physical_qubits")
        return None

    inst_names = {n: _display_name(n, per) for n, per in res.items()}

    def make(key, ylabel, fname, ascending, logy=False):
        rows = []
        for n, per in res.items():
            vals = {e: metric(per.get(e), key) for e in encodings}
            # Sortierschluessel = Mittel der vorhandenen Werte (inf bei TTS=None)
            present = [v for v in vals.values() if v is not None]
            if not present:
                continue
            if key == "tts":
                # None (success=0) -> inf fuer Sortierung; inf-Punkte nicht geplottet
                sortkey = sum((v if v is not None else float("inf"))
                              for v in vals.values()) / len(vals)
            else:
                sortkey = sum(present) / len(present)
            rows.append((n, vals, sortkey))
        rows.sort(key=lambda t: t[2], reverse=not ascending)

        labels = [inst_names[n] for n, _, _ in rows]
        xs = range(len(rows))
        fig, ax = plt.subplots(figsize=(16, 5))
        for e in encodings:
            ys = [v[e] if v[e] is not None else float("nan")
                  for _, v, _ in rows]
            ax.plot(xs, ys, marker=ENC_MARKERS[e], color=ENC_COLORS[e],
                    label=e, linewidth=1.5, markersize=4,
                    markeredgecolor="black", markeredgewidth=0.3)
        ax.set_xticks(list(xs))
        ax.set_xticklabels(labels, rotation=90, fontsize=6)
        ax.set_ylabel(ylabel)
        ax.set_xlim(-0.6, len(rows) - 0.4)
        if logy:
            ax.set_yscale("log")
        else:
            ax.set_ylim(bottom=0)
        ax.grid(True, axis="y", which="both", linestyle=":", linewidth=0.6,
                alpha=0.6)
        ax.legend(title="encoding", frameon=True)
        fig.tight_layout()
        out = run_dir / fname
        fig.savefig(out, dpi=160, facecolor="white")
        print(f"Plot: {out}")
        try:
            PICTURES_DIR.mkdir(parents=True, exist_ok=True)
            fig.savefig(PICTURES_DIR / fname, dpi=160, facecolor="white")
            print(f"Plot: {PICTURES_DIR / fname}")
        except Exception as e:
            print(f"  [!] Kopie in pictures/ fehlgeschlagen: {e}")
        plt.close(fig)

    make("success_rate", "success rate", "success_rate_vs_instance.png",
         ascending=False)
    make("tts", "TTS$_{99}$ (QPU) [s]", "tts_vs_instance.png",
         ascending=True, logy=True)
    make("max_chain", "max chain length", "max_chain_vs_instance.png",
         ascending=True)
    make("qubits", "physical qubits", "qubits_vs_instance.png",
         ascending=True)


if __name__ == "__main__":
    main()
