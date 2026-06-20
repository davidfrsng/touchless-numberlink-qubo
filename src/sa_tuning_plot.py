"""TTS-Vergleich baseline vs. getunt fuer das SA-Tuning (0 QPU, aus summary.json).

Liest die summary.json der SA-Tuning-Laeufe (cell + edge) und zeichnet pro
Instanz zwei Balken (untunte Baseline vs. getunte Config) fuer TTS_99 [s] auf
log-Skala. Instanzen sind nach getuntem TTS aufsteigend sortiert (bestes zuerst).
Zwei Subplots: cell und edge. Train- und Test-Instanzen werden zusammengefasst.

Das Bild enthaelt bewusst keinen Gesamttitel (Caption wird im BA-Text gesetzt).

Aufruf:  python sa_tuning_plot.py [cell_summary.json] [edge_summary.json]
Ausgabe: sa_tuning_tts.png (Default neben diesem Skript in results/).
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
    "cell": ROOT / "results/sa_tuning_cell/_generalization/2026-06-10_18-42-00/summary.json",
    "edge": ROOT / "results/sa_tuning_edge/_generalization/2026-06-10_19-33-56/summary.json",
}
C_BASE = "#b0b0b0"   # untunte Baseline (grau)
C_TUNED = "#2c7fb8"  # getunte Config (blau)


def _collect(summary):
    """instance -> (baseline_tts, tuned_tts); Train+Test zusammen. None = kein
    gueltiges TTS (Instanz wurde nicht geloest)."""
    tuned, base = {}, {}
    for blk in ("train_results", "test_results_generalization"):
        for inst, r in summary.get(blk, {}).items():
            tuned[inst] = r.get("tts_99_wall_seconds")
    b = summary.get("baseline_results", {})
    for blk in ("train", "test"):
        for inst, r in b.get(blk, {}).items():
            base[inst] = r.get("tts_99_wall_seconds")
    insts = list(tuned)
    # nach getuntem TTS aufsteigend (bestes zuerst); None ans Ende.
    insts.sort(key=lambda i: (tuned[i] is None, tuned[i] or 0.0))
    return insts, base, tuned


def _draw(ax, insts, base, tuned, title):
    x = np.arange(len(insts))
    w = 0.4
    bvals = [base.get(i) if base.get(i) is not None else np.nan for i in insts]
    tvals = [tuned.get(i) if tuned.get(i) is not None else np.nan for i in insts]
    ax.bar(x - w / 2, bvals, w, label="baseline (2000x1000)", color=C_BASE)
    ax.bar(x + w / 2, tvals, w, label="tuned (125x16000)", color=C_TUNED)
    ax.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels(insts, rotation=45, ha="right", fontsize=8)
    ax.set_ylabel(r"TTS$_{99}$ [s]")
    ax.set_title(title)
    ax.grid(axis="y", which="both", ls=":", lw=0.5, alpha=0.5)
    # Instanzen ohne gueltige Baseline-Loesung markieren.
    ymin, _ = ax.get_ylim()
    for k, i in enumerate(insts):
        if base.get(i) is None:
            ax.text(x[k] - w / 2, ymin * 1.5, "no\nvalid", ha="center",
                    va="bottom", fontsize=6, color="#7a0000", rotation=0)
    ax.legend(fontsize=8, loc="upper left")


def main():
    paths = {"cell": DEFAULTS["cell"], "edge": DEFAULTS["edge"]}
    if len(sys.argv) >= 3:
        paths = {"cell": Path(sys.argv[1]), "edge": Path(sys.argv[2])}

    for enc in ("cell", "edge"):
        s = json.loads(Path(paths[enc]).read_text(encoding="utf-8"))
        insts, base, tuned = _collect(s)
        fig, ax = plt.subplots(figsize=(7, 5), constrained_layout=True)
        _draw(ax, insts, base, tuned, f"{enc} encoding")
        out = ROOT / "results" / f"sa_tuning_tts_{enc}.png"
        fig.savefig(out, dpi=160)
        plt.close(fig)
        print(f"Plot: {out}")


if __name__ == "__main__":
    main()
