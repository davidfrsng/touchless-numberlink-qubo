"""TTS-Vergleich baseline vs. getunt fuer das QA-Tuning (0 QPU, aus summary.json).

Analog zu sa_tuning_plot.py, aber fuer QA: TTS_99 in QPU-Sekunden, und die
Instanzen sind nach maximaler Chain-Laenge (aufsteigend) sortiert - das ist die
fuer QA relevante Haerte-/Embedding-Metrik und fuer ALLE Instanzen definiert
(auch fuer die, die kein gueltiges TTS liefern, weil sie scheitern).

Zwei getrennte Bilder (cell, edge), je ohne Titel (Caption im BA-Text).

Aufruf:  python qa_tuning_plot.py [cell_summary.json] [edge_summary.json]
Ausgabe: qa_tuning_tts_cell.png / qa_tuning_tts_edge.png (in results/).
"""
import sys
import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
DEFAULTS = {
    "cell": ROOT / "results/qa_tuning_cell/_generalization/2026-07-18_17-15-52/summary.json",
    "edge": ROOT / "results/qa_tuning_edge/_generalization/2026-07-18_17-57-16/summary.json",
}
C_BASE = "#b0b0b0"   # untunte/naive Baseline (grau)
C_TUNED = "#2c7fb8"  # getunte Config (blau)
TTS = "tts_99_qpu_seconds"


def _collect(summary):
    """instance -> (baseline_tts, tuned_tts, max_chain); Train+Test zusammen,
    sortiert nach max_chain aufsteigend. None = kein gueltiges TTS."""
    tuned, base = {}, {}
    for blk in ("train_results", "test_results_generalization"):
        for inst, r in summary.get(blk, {}).items():
            tuned[inst] = r.get(TTS)
    b = summary.get("baseline_results", {})
    for blk in ("train", "test"):
        for inst, r in b.get(blk, {}).items():
            base[inst] = r.get(TTS)
    emb = summary.get("seeds", {}).get("embedding_per_instance", {})
    mc = {i: emb.get(i, {}).get("max_chain_length") for i in tuned}
    insts = list(tuned)
    # nach getuntem TTS aufsteigend (None = ungeloest ans Ende).
    insts.sort(key=lambda i: (tuned[i] is None,
                              tuned[i] if tuned[i] is not None else 0.0))
    return insts, base, tuned, mc


def _draw(ax, insts, base, tuned, mc, ylim=None):
    x = np.arange(len(insts))
    w = 0.4
    bvals = [base.get(i) if base.get(i) is not None else np.nan for i in insts]
    tvals = [tuned.get(i) if tuned.get(i) is not None else np.nan for i in insts]
    ax.bar(x - w / 2, bvals, w, label="baseline", color=C_BASE)
    ax.bar(x + w / 2, tvals, w, label="tuned", color=C_TUNED)
    ax.set_yscale("log")
    if ylim is not None:
        ax.set_ylim(ylim)
    ax.set_xticks(x)
    ax.set_xticklabels(insts, rotation=45, ha="right", fontsize=8)
    ax.set_ylabel(r"TTS$_{99}$ [s] (QPU)")
    ax.grid(axis="y", which="both", ls=":", lw=0.5, alpha=0.5)
    ymin, _ = ax.get_ylim()
    for k, i in enumerate(insts):
        if base.get(i) is None:
            ax.text(x[k] - w / 2, ymin * 1.4, "✗", ha="center", va="bottom",
                    fontsize=8, color="#555555")
        if tuned.get(i) is None:
            ax.text(x[k] + w / 2, ymin * 1.4, "✗", ha="center", va="bottom",
                    fontsize=8, color="#7a0000")
    ax.legend(fontsize=8, loc="upper left")


def main():
    paths = {"cell": DEFAULTS["cell"], "edge": DEFAULTS["edge"]}
    if len(sys.argv) >= 3:
        paths = {"cell": Path(sys.argv[1]), "edge": Path(sys.argv[2])}

    data = {}
    for enc in ("cell", "edge"):
        s = json.loads(Path(paths[enc]).read_text(encoding="utf-8"))
        data[enc] = _collect(s)
    # Gemeinsame y-Skala ueber beide Encodings (cell+edge vergleichbar).
    vals = [v for insts, base, tuned, mc in data.values() for d in (base, tuned)
            for v in d.values() if v is not None]
    ylim = (min(vals) / 1.5, max(vals) * 1.5)
    for enc in ("cell", "edge"):
        insts, base, tuned, mc = data[enc]
        fig, ax = plt.subplots(figsize=(7.5, 5), constrained_layout=True)
        _draw(ax, insts, base, tuned, mc, ylim=ylim)
        out = ROOT / "results" / f"qa_tuning_tts_{enc}.png"
        fig.savefig(out, dpi=160)
        plt.close(fig)
        print(f"Plot: {out}")


if __name__ == "__main__":
    main()
