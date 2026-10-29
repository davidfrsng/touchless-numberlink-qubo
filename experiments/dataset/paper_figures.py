"""Paper figures (no title and no axis labels - both are set in LaTeX via \\plotaxes in main.tex;
square, small legend, axes fitted to the data).

RQ1: TTS99 per solved instance, cell vs edge, (a) SA and (b) QA at 400 us. Same data and
     cactus layout as results/final_dataset_analysis/RQ1/{SA,QA}/2_tts99.png
     (results/dataset/instance_arm.parquet of the joined dataset); blue = edge, orange = cell.
RQ3: CEGAR vs control (per_instance and iteration_curves of
     results/final_dataset_analysis/results.json); green = CEGAR, violet = control. Line
     widths and markers as RQ1, fonts x1.4. In the paper: success over the iterations for
     SA cell and SA edge; the cactus plots and cycles over the iterations of SA cell go to
     results/final_dataset_analysis/plots_staged.
Limitations: fitted QA success rate vs. grid size N (experiments/dataset/scaling.py).

Usage (repo root): python experiments/dataset/paper_figures.py . <paper_pictures_dir>"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _log_fit(ax, vals):
    """Log y-axis fitted to the data, full decades."""
    ax.set_yscale("log")
    ax.set_ylim(10.0 ** np.floor(np.log10(min(vals))), 10.0 ** np.ceil(np.log10(max(vals) * 1.01)))
    ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())


def rq1_tts(root, out, qa_time=400):
    # tts99_s of the joined dataset = tts_qpu of analysis.json (checked number by number in analysis_rq.py)
    ia = pd.read_parquet(root / "results/dataset/instance_arm.parquet",
                         columns=["instance", "arm", "annealing_time_us", "tts99_s"])
    style = {"cell": ("#ff7f0e", "s", "Cell encoding"), "edge": ("#1f77b4", "o", "Edge encoding")}
    for solver, fname in (("sa", "rq1_tts_sa.png"), ("qa", "rq1_tts_qa.png")):
        with plt.rc_context({"font.size": 17, "axes.labelsize": 18, "xtick.labelsize": 16,
                             "ytick.labelsize": 16}):
            fig, ax = plt.subplots(figsize=(6.4, 6.4))
            allv, xmax = [], 0
            for enc in ("cell", "edge"):
                col, mk, name = style[enc]
                rows = ia[(ia.arm == f"{solver}_{enc}") & ((ia.annealing_time_us == qa_time) if solver == "qa"
                                                          else ia.annealing_time_us.isna())]
                assert len(rows) == 103 and rows.instance.is_unique, (solver, enc, len(rows))
                v = np.sort([x for x in rows.tts99_s if x is not None and math.isfinite(x)])
                allv += list(v)
                xmax = max(xmax, len(v))
                ax.plot(np.arange(1, len(v) + 1), v, "-" + mk, color=col,
                        ms=3.5 if len(v) <= 60 else 2.2, lw=1.6, label=f"{name} ({len(v)} solved)")
            _log_fit(ax, allv)
            ax.set_xlim(0.5, xmax + 0.5)
            ax.grid(alpha=0.3)
            ax.legend(loc="lower right", frameon=True, framealpha=0.9, fontsize=11)
            fig.tight_layout(pad=0.3)    # small margin, axis labels come from LaTeX
            fig.tight_layout(pad=0.3)    # 2nd pass: the larger axes may get wider tick labels
            fig.savefig(out / fname, dpi=300)
            plt.close(fig)
            print(fname, "y:", ax.get_ylim(), "solved:", xmax)


# RQ1 fonts x1.4: the RQ3 plots are printed at column width (2x2), RQ1 at 0.42 page width
RQ3_RC = {"font.size": 24, "axes.labelsize": 25, "xtick.labelsize": 22, "ytick.labelsize": 22}
RQ3_CURVES = (("cegar", "#2ca02c", "o", "CEGAR"), ("control", "#9467bd", "s", "Control"))


def _rq3_finish(ax, path, loc="lower right"):
    ax.grid(alpha=0.3)
    ax.legend(loc=loc, frameon=True, framealpha=0.9, fontsize=15)
    ax.figure.tight_layout(pad=0.3)
    ax.figure.tight_layout(pad=0.3)    # 2nd pass: the larger axes may get wider tick labels
    ax.figure.savefig(path, dpi=300)
    plt.close(ax.figure)
    print(path.name, "y:", ax.get_ylim())


def rq3_cegar(root, out, staged, arm="sa_cell"):
    """Paper: success over the iterations for SA cell and SA edge (shared y-axis). Staged
    (results/final_dataset_analysis/plots_staged, no longer in the paper): the four cactus
    plots of SA cell and its cycles over the iterations."""
    r = json.load(open(root / "results/final_dataset_analysis/results.json", encoding="utf-8"))
    per = r["per_instance"][arm]
    n = len(per)
    staged.mkdir(parents=True, exist_ok=True)
    # plots 1-4 (staged): cactus over the instances, each curve sorted on its own
    for m, fname in (("cycles", "rq3_cegar_cycles.png"), ("success", "rq3_cegar_success.png"),
                     ("arpd", "rq3_cegar_arpd.png"), ("tts", "rq3_cegar_tts.png")):
        with plt.rc_context(RQ3_RC):
            fig, ax = plt.subplots(figsize=(6.4, 6.4))
            allv, xmax = [], 0
            for b, col, mk, name in RQ3_CURVES:
                v = [row[f"{m}_{b}"] for row in per]
                if m == "tts":
                    v = [x for x in v if x is not None and math.isfinite(x)]
                    name = f"{name} ({len(v)})"    # number of solved instances
                v = np.sort(np.asarray(v, float))
                allv += list(v)
                xmax = max(xmax, len(v))
                ax.plot(np.arange(1, len(v) + 1), v, "-" + mk, color=col, ms=3.5, lw=1.6, label=name)
            if m == "tts":
                _log_fit(ax, allv)
            else:
                ax.set_ylim(0, max(allv) * 1.05)
            ax.set_xlim(0.5, xmax + 0.5)
            # cactus curves rise to the right -> upper left is free; ARPD also lower right
            _rq3_finish(ax, staged / fname, loc="lower right" if m == "arpd" else "upper left")
    # mean over the instances per iteration: success for SA cell and SA edge side by side in the
    # paper (same y-axis, so the two panels are directly comparable), cycles of SA cell staged
    plots = (("success", "sa_cell", out / "rq3_cegar_success_iter.png"),
             ("success", "sa_edge", out / "rq3_cegar_success_iter_edge.png"),
             ("cycles", "sa_cell", staged / "rq3_cegar_cycles_iter.png"))
    top_success = max(row[f"success_{b}"] for a in ("sa_cell", "sa_edge")
                      for row in r["iteration_curves"][a] for b in ("cegar", "control"))
    for m, a, path in plots:
        cv = r["iteration_curves"][a]
        its = [row["it"] for row in cv]
        with plt.rc_context(RQ3_RC):
            fig, ax = plt.subplots(figsize=(6.4, 6.4))
            top = 0
            for b, col, mk, name in RQ3_CURVES:
                y = [row[f"{m}_{b}"] for row in cv]
                top = max(top, max(y))
                ax.plot(its, y, "-" + mk, color=col, ms=3.5, lw=1.6, label=name)
            ax.set_xticks(its)
            ax.set_xlim(min(its) - 0.3, max(its) + 0.3)
            if m == "success":
                ax.set_ylim(0, top_success * 1.05)
            else:
                ax.set_ylim(1, top * 1.05)                     # cycles stay between 1.5 and 2.2
            _rq3_finish(ax, path)
    print(arm, "instances:", n)


def limits_qa(out):
    """Limitations: fitted QA success rate vs. N, cell and edge, without bands and points
    (= results/final_dataset_analysis/scaling/erfolgsrate_vs_N_qa_zoom_ohne_band.png)."""
    import scaling
    rows = scaling.load()
    scaling.check(rows)
    scaling.plot_zoom(out, rows, labels=False, bands=(False,), fname="limits_qa_success_vs_N.png")
    print("limits_qa_success_vs_N.png")


if __name__ == "__main__":
    root, out = Path(sys.argv[1]), Path(sys.argv[2])
    rq1_tts(root, out)
    rq3_cegar(root, out, root / "results/final_dataset_analysis/plots_staged")
    limits_qa(out)
