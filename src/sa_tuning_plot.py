"""TTS-Vergleich baseline vs. getunt fuer das SA-Tuning (0 QPU, aus summary.json).

TTS_99 wird SUCCESS-BASIERT berechnet (Anteil Runs mit verifiziert gueltiger
Loesung, BA-Definition eq:tts). Die summary.json aelterer Laeufe speichert unter
tts_99_wall_seconds noch das read-level-p_gs-basierte TTS; daraus wird hier die
mittlere Wall-Zeit exakt zurueckgerechnet (mean_wall = tts*ln(1-p_gs)/ln(0.01))
und mit success_rate neu ausgewertet. Fuer cell 6x6_v5 (tuned) ist p_gs=0 und
damit nicht rueckrechenbar - die mittlere Wall-Zeit stammt dort aus einem
deterministischen CPU-Re-Run (results/sa_tuning_cell/_rerun_6x6v5.json).

Zwei Bilder (cell, edge), Instanzen nach getuntem TTS aufsteigend sortiert.

Aufruf:  python sa_tuning_plot.py [cell_summary.json] [edge_summary.json]
Ausgabe: results/sa_tuning_tts_{cell,edge}.png
"""
import sys
import json
import math
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
DEFAULTS = {
    "cell": ROOT / "results/sa_tuning_cell/_generalization/2026-06-20_11-11-53/summary.json",
    "edge": ROOT / "results/sa_tuning_edge/_generalization/2026-06-20_12-42-04/summary.json",
}
# Re-Run-Override fuer nicht-rueckrechenbare Instanzen (p_gs=0, tts=None trotz
# success>0): (enc, tuned/base, instance) -> mean_wall_seconds.
RERUN_FILES = {
    ("cell", "tuned", "6x6_v5"): ROOT / "results/sa_tuning_cell/_rerun_6x6v5.json",
}
LABELS = ("baseline (1000x1000)", "tuned (31x32000)")
C_BASE = "#b0b0b0"
C_TUNED = "#2c7fb8"


def _tts_99(mean_run, p):
    if mean_run is None or p is None:
        return None
    if p >= 1.0:
        return mean_run
    if p <= 0.0:
        return None
    return mean_run * math.log(0.01) / math.log(1.0 - p)


def _mean_wall(rec):
    """mittlere Wall-Zeit aus gespeichertem (read-p_gs-basiertem) tts zurueckrechnen."""
    tts, p = rec.get("tts_99_wall_seconds"), rec.get("read_level_p_gs")
    if tts is None or p is None:
        return None
    if p >= 1.0:
        return tts
    if p <= 0.0:
        return None
    return tts * math.log(1.0 - p) / math.log(0.01)


def _override(enc, kind, inst):
    f = RERUN_FILES.get((enc, kind, inst))
    if f is None or not f.exists():
        return None
    return json.loads(f.read_text(encoding="utf-8")).get("mean_wall_seconds")


def _collect(summary, enc):
    tuned, base = {}, {}
    for blk in ("train_results", "test_results_generalization"):
        for inst, r in summary.get(blk, {}).items():
            tuned[inst] = r
    b = summary.get("baseline_results", {})
    for blk in ("train", "test"):
        for inst, r in b.get(blk, {}).items():
            base[inst] = r
    tuned_tts, base_tts = {}, {}
    for kind, dd, out in (("tuned", tuned, tuned_tts), ("base", base, base_tts)):
        for inst, r in dd.items():
            mw = _override(enc, kind, inst) or _mean_wall(r)
            out[inst] = _tts_99(mw, r.get("success_rate", 0.0)) if mw is not None else None
    insts = list(tuned_tts)
    insts.sort(key=lambda i: (tuned_tts[i] is None, tuned_tts[i] or 0.0))
    return insts, base_tts, tuned_tts


def _draw(ax, insts, base, tuned, title, ylim=None):
    x = np.arange(len(insts))
    w = 0.4
    bvals = [base.get(i) if base.get(i) is not None else np.nan for i in insts]
    tvals = [tuned.get(i) if tuned.get(i) is not None else np.nan for i in insts]
    ax.bar(x - w / 2, bvals, w, label=LABELS[0], color=C_BASE)
    ax.bar(x + w / 2, tvals, w, label=LABELS[1], color=C_TUNED)
    ax.set_yscale("log")
    if ylim is not None:
        ax.set_ylim(ylim)
    ax.set_xticks(x)
    ax.set_xticklabels(insts, rotation=45, ha="right", fontsize=8)
    ax.set_ylabel(r"TTS$_{99}$ [s]")
    ax.set_title(title)
    ax.grid(axis="y", which="both", ls=":", lw=0.5, alpha=0.5)
    ymin, ymax = ax.get_ylim()
    for k, i in enumerate(insts):
        if base.get(i) is None:
            ax.text(x[k] - w / 2, ymin * 1.5, "no\nvalid", ha="center",
                    va="bottom", fontsize=6, color="#7a0000")
        # abgeschnittene Balken (ueber der gemeinsamen Skala) mit Wert annotieren.
        for val, xoff, col in ((base.get(i), -w / 2, C_BASE),
                               (tuned.get(i), w / 2, C_TUNED)):
            if val is not None and val > ymax:
                ax.annotate(f"{val:.0f}s", xy=(x[k] + xoff, ymax), ha="center",
                            va="top", fontsize=6, color=col,
                            xytext=(0, -1), textcoords="offset points")
    ax.legend(fontsize=8, loc="upper left")


def main():
    paths = {"cell": DEFAULTS["cell"], "edge": DEFAULTS["edge"]}
    if len(sys.argv) >= 3:
        paths = {"cell": Path(sys.argv[1]), "edge": Path(sys.argv[2])}
    data = {}
    for enc in ("cell", "edge"):
        s = json.loads(Path(paths[enc]).read_text(encoding="utf-8"))
        data[enc] = _collect(s, enc)
    # Gemeinsame y-Skala ueber beide Encodings (cell+edge vergleichbar). Der
    # obere Rand wird am "normalen" Maximum abgeschnitten (Extremausreisser wie
    # 6x6_v5 > 30x Median wuerden die Skala sonst stauchen); abgeschnittene
    # Balken werden in _draw mit ihrem echten Wert annotiert.
    vals = [v for _, base, tuned in data.values() for d in (base, tuned)
            for v in d.values() if v is not None]
    med = float(np.median(vals))
    capped = [v for v in vals if v <= med * 30]
    ylim = (min(vals) / 1.5, (max(capped) if capped else max(vals)) * 1.5)
    for enc in ("cell", "edge"):
        insts, base, tuned = data[enc]
        fig, ax = plt.subplots(figsize=(7, 5), constrained_layout=True)
        _draw(ax, insts, base, tuned, f"{enc} encoding", ylim=ylim)
        out = ROOT / "results" / f"sa_tuning_tts_{enc}.png"
        fig.savefig(out, dpi=160)
        plt.close(fig)
        print(f"Plot: {out}")


if __name__ == "__main__":
    main()
