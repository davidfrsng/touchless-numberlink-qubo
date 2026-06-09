"""Best-Practice-Visualisierung fuer cell_vs_edge_qa.

Liest die summary.json eines Laufs und zeichnet die Encodings (cell vs edge)
als gruppierte Balken ueber die nach Haerte sortierten Instanzen - ein
Multi-Panel-Ueberblick der wichtigsten Benchmark-Metriken. Speichert
cell_vs_edge_overview.png in den Lauf-Ordner.

Aufruf:
  python visualize.py [run_dir]    # ohne Argument: neuester Lauf unter
                                    # results/cell_vs_edge_qa/
"""
import sys
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # non-interaktiv, nur Datei-Export
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS = ROOT / "results" / "cell_vs_edge_qa"

# Feste, gut unterscheidbare Encoding-Farben (colorblind-tauglich).
ENC_COLOR = {"cell": "#0072B2", "edge": "#D55E00"}

# (titel, pfad, log-y?). Ein Panel pro Eintrag.
PANELS = [
    ("Erfolgsrate", ("aggregate", "success_rate"), False),
    ("Approximation-Ratio (best)", ("aggregate", "approximation_ratio_best"), False),
    ("p_gs (read-level)", ("aggregate", "ground_state_probability_read_level"), False),
    ("max Kettenlaenge", ("embedding", "max_chain_length"), False),
    ("Chain-Break (max, mittel)", ("aggregate", "mean_chain_break_fraction_max"), False),
    ("phys. Qubits", ("embedding", "physical_qubits"), False),
    ("TTS_99 QPU [s]", ("aggregate", "tts_99_to_solution_qpu_seconds"), True),
    ("Variablen (nach Fixing)", ("qubo", "num_variables_after_fixing"), False),
]


def _dig(block, path):
    cur = block
    for k in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    return cur


def latest_run_dir():
    cands = [p for p in RESULTS.glob("*") if (p / "summary.json").exists()]
    if not cands:
        return None
    return sorted(cands, key=lambda p: p.name)[-1]


def visualize(run_dir):
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    encodings = summary["metadata"]["encodings"]
    results = summary["results"]
    order = summary["instances_sorted_by_hardness"]
    n = len(order)
    x = list(range(n))
    width = 0.8 / max(1, len(encodings))

    n_panels = len(PANELS)
    ncols = 2
    nrows = (n_panels + ncols - 1) // ncols
    fig, axes = plt.subplots(nrows, ncols, figsize=(7 * ncols, 3.2 * nrows))
    axes = axes.flatten()

    for ax, (title, path, logy) in zip(axes, PANELS):
        for j, enc in enumerate(encodings):
            vals, missing = [], []
            for name in order:
                v = _dig(results.get(name, {}).get(enc, {}), path)
                vals.append(0.0 if v is None else float(v))
                missing.append(v is None)
            offs = [xi + (j - (len(encodings) - 1) / 2) * width for xi in x]
            bars = ax.bar(offs, vals, width, label=enc,
                          color=ENC_COLOR.get(enc), edgecolor="black",
                          linewidth=0.4)
            # n/a-Balken markieren (kein Wert / nicht loesbar bzw. kein theo_min)
            for b, miss in zip(bars, missing):
                if miss:
                    b.set_hatch("//")
                    b.set_alpha(0.35)
        ax.set_title(title, fontsize=11)
        ax.set_xticks(x)
        ax.set_xticklabels(order, rotation=45, ha="right", fontsize=8)
        ax.grid(axis="y", alpha=0.3)
        if logy:
            ax.set_yscale("log")
        ax.legend(fontsize=8)

    for ax in axes[n_panels:]:
        ax.axis("off")

    fig.suptitle(
        "cell vs edge (QA) - Instanzen nach Haerte aufsteigend  "
        f"[{run_dir.name}]", fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.97])
    out = run_dir / "cell_vs_edge_overview.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"Plot: {out}")
    return out


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_run_dir()
    if run_dir is None or not (run_dir / "summary.json").exists():
        print("[X] keine summary.json gefunden. Aufruf: python visualize.py [run_dir]")
        sys.exit(1)
    visualize(run_dir)


if __name__ == "__main__":
    main()
