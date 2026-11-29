"""Paper figures (no title and no axis labels - both are set in LaTeX via \\plotaxes in main.tex;
square, small legend, axes fitted to the data).

RQ1 (Fig. 5): TTS99 of the solved instances over the free cells mn - 2k, cell vs edge, (a) SA and
     (b) QA at 400 us (rq1_tts_free; same data and fits as
     results/final_dataset_analysis/RQ1/free_cell); blue = cell, orange = edge. The former
     cactus plot (rq1_tts) is no longer in the paper.
RQ3: CEGAR vs control (per_instance and iteration_curves of
     results/final_dataset_analysis/results.json); green = CEGAR, violet = control. Line
     widths and markers as RQ1, fonts x1.4. In the paper: success over the iterations for
     SA cell and SA edge with the control and all CEGAR variants of the dataset, colours as in
     results/final_dataset_analysis/cegar_variants (orange = Control, blue = CEGAR-C (cascade),
     green = CEGAR-L (log term), red = CEGAR-LA (log term in all colours); the control is the
     same in every variant); the cactus plots and
     cycles over the iterations of SA cell go to results/final_dataset_analysis/plots_staged.
     Also cycles in the lowest-energy read of each iteration, unsolved runs only, for SA cell
     and SA edge (low_cyc_unsolved_* of the iteration curves; same colours and y-axis).
Limitations (Fig. 7): success rate over the free cells mn - 2k, SA vs QA, (a) cell and (b) edge
(limits_success_free; green = SA, violet = QA). The former QA fits over N and the maximum chain
length (limits_qa, limits_qa_chain, experiments/dataset/scaling.py) are no longer in the paper.

Output: the paper PNGs go to <out>; the numbers behind them (per figure and series: n, Spearman
rho and p, fit and its parameters, axis ranges; the SAT success rate of Fig. 7) go to
<out>/stats.json and, as one table per figure, to <out>/stats.md. The staged plots go to
results/final_dataset_analysis/plots_staged. Needs the final dataset in results/dataset/.

Usage (repo root): python experiments/dataset/paper_figures.py . [<out>]
(<out> defaults to results/final_dataset_analysis/paper_figures)"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

STATS = {"figures": {}}    # filled while plotting, written by write_stats


def _record(path, ax=None, **kw):
    """Stats of one written figure, keyed by its file name (axis ranges from ax)."""
    d = STATS["figures"].setdefault(path.name, {"dir": path.parent.as_posix()})
    if ax is not None:
        d.update(x_range=[float(v) for v in ax.get_xlim()], y_range=[float(v) for v in ax.get_ylim()],
                 y_scale=ax.get_yscale())
    d.update(kw)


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
        # printed side by side in one column like the RQ3 pair -> same fonts as RQ3
        with plt.rc_context(RQ3_RC):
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
            ax.legend(loc="lower right", frameon=True, framealpha=0.9, fontsize=15)
            fig.tight_layout(pad=0.3)    # small margin, axis labels come from LaTeX
            fig.tight_layout(pad=0.3)    # 2nd pass: the larger axes may get wider tick labels
            fig.savefig(out / fname, dpi=300)
            plt.close(fig)
            print(fname, "y:", ax.get_ylim(), "solved:", xmax)


# fonts x1.4 of the former RQ1 setting: these plots are printed in pairs at column width
RQ3_RC ={"font.size": 24, "axes.labelsize": 25, "xtick.labelsize": 22, "ytick.labelsize": 22}
RQ3_CURVES = (("cegar", "#2ca02c", "o", "CEGAR"), ("control", "#9467bd", "s", "Control"))
# success over the iterations in the paper: CEGAR variants (results.json "variants"), then control
RQ3_VARIANTS = (("cascade", "#1f77b4", "o", "CEGAR-C"), ("log", "#2ca02c", "D", "CEGAR-L"),
                ("log_allcolors", "#d62728", "^", "CEGAR-LA"))
RQ3_CONTROL = ("control", "#ff7f0e", "s", "Control")


def _rq3_finish(ax, path, loc="lower right"):
    """loc=None: no legend (the paper's 2x2 CEGAR figure shows one legend, in panel (b))."""
    ax.grid(alpha=0.3)
    if loc:
        ax.legend(loc=loc, frameon=True, framealpha=0.9, fontsize=15)
    ax.figure.tight_layout(pad=0.3)
    ax.figure.tight_layout(pad=0.3)    # 2nd pass: the larger axes may get wider tick labels
    ax.figure.savefig(path, dpi=300)
    plt.close(ax.figure)
    print(path.name, "y:", ax.get_ylim())
    _record(path, ax, curves=[line.get_label() for line in ax.get_lines()])


def rq3_cegar(root, out, staged, arm="sa_cell"):
    """Paper: success over the iterations for SA cell and SA edge (y-axis per encoding up to the next 0.1), all CEGAR
    variants and the control. Staged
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
    var = r["variants"]

    def curves(m, a):
        """(y, colour, marker, label) per curve: success -> the control, then every variant with
        arm a (the control is identical in all variants, checked by analysis.py); cycles ->
        cascade only."""
        if m != "success":
            return [([row[f"{m}_{b}"] for row in r["iteration_curves"][a]], col, mk, name)
                    for b, col, mk, name in RQ3_CURVES]
        out = [([row["success_cegar"] for row in var[v]["iteration_curves"][a]], col, mk, name)
               for v, col, mk, name in RQ3_VARIANTS if a in var.get(v, {}).get("iteration_curves", {})]
        b, col, mk, name = RQ3_CONTROL            # legend order: Control, CEGAR-C, CEGAR-L, CEGAR-LA
        return [([row["success_control"] for row in r["iteration_curves"][a]], col, mk, name)] + out

    for m, a, path in plots:
        cv = r["iteration_curves"][a]
        its = [row["it"] for row in cv]
        with plt.rc_context(RQ3_RC):
            fig, ax = plt.subplots(figsize=(6.4, 6.4))
            top = 0
            for y, col, mk, name in curves(m, a):
                top = max(top, max(y))
                ax.plot(its, y, "-" + mk, color=col, ms=3.5, lw=1.6, label=name)
            ax.set_xticks(its)
            ax.set_xlim(min(its) - 0.3, max(its) + 0.3)
            if m == "success":
                ax.set_ylim(0, math.ceil(top * 1.05 * 10) / 10)   # own axis per encoding, next 0.1
            else:
                ax.set_ylim(1, top * 1.05)                     # cycles stay between 1.5 and 2.2
            # 2x2 figure in the paper: only the SA edge success panel (all four curves) has a legend
            _rq3_finish(ax, path, loc=None if path.name.startswith("rq3_cegar_success_iter") else "lower right")
    print(arm, "instances:", n)
    STATS["rq3_cegar_staged_instances"] = {arm: n}


def rq3_legend(out):
    """Shared one-row legend above the paper's CEGAR figure (Control and the CEGAR variants);
    the four panels themselves carry no legend. Sized for the column width (7 pt font)."""
    handles = [plt.Line2D([], [], color=col, marker=mk, lw=1.6, ms=3.5, label=name)
               for _, col, mk, name in (RQ3_CONTROL,) + RQ3_VARIANTS]
    fig = plt.figure(figsize=(3.3, 0.22))
    fig.legend(handles=handles, loc="center", ncol=len(handles), frameon=False, fontsize=7,
               handlelength=2.2, columnspacing=1.6)
    fig.savefig(out / "rq3_legend.png", dpi=600, bbox_inches="tight", pad_inches=0.01)
    plt.close(fig)
    print("rq3_legend.png")
    _record(out / "rq3_legend.png", entries=[h.get_label() for h in handles])


def rq3_cycles_unsolved(root, out):
    """Paper: cycles in the lowest-energy read of each iteration (sampled QUBO with cycle terms;
    edge: edge view, as CEGAR detects them), only runs the branch leaves unsolved; control and
    all CEGAR variants, shared y-axis for SA cell and SA edge."""
    var = json.load(open(root / "results/final_dataset_analysis/results.json", encoding="utf-8"))["variants"]
    data = {}
    for a, fname in (("sa_cell", "rq3_cycles_unsolved.png"), ("sa_edge", "rq3_cycles_unsolved_edge.png")):
        have = [v for v, *_ in RQ3_VARIANTS if a in var.get(v, {}).get("iteration_curves", {})]
        cv0 = var[have[0]]["iteration_curves"][a]
        curves = [([row["low_cyc_unsolved_control"] for row in cv0],) + RQ3_CONTROL[1:]]
        curves += [([row["low_cyc_unsolved_cegar"] for row in var[v]["iteration_curves"][a]], col, mk, name)
                   for v, col, mk, name in RQ3_VARIANTS if v in have]
        data[a] = ([row["it"] for row in cv0], curves, out / fname)
    top = max(max(y) for its, curves, _ in data.values() for y, *_ in curves)
    for its, curves, path in data.values():
        with plt.rc_context(RQ3_RC):
            fig, ax = plt.subplots(figsize=(6.4, 6.4))
            for y, col, mk, name in curves:
                ax.plot(its, y, "-" + mk, color=col, ms=3.5, lw=1.6, label=name)
            ax.set_xticks(its)
            ax.set_xlim(min(its) - 0.3, max(its) + 0.3)
            ax.set_ylim(0, top * 1.05)
            _rq3_finish(ax, path, loc=None)          # legend in the success panel of SA edge


def limits_qa(out):
    """Limitations: fitted QA success rate vs. N, cell and edge, without bands and points
    (= results/final_dataset_analysis/scaling/erfolgsrate_vs_N_qa_zoom_ohne_band.png)."""
    import scaling
    rows = scaling.load()
    scaling.check(rows)
    scaling.plot_zoom(out, rows, labels=False, bands=(False,), fname="limits_qa_success_vs_N.png", stats=True)
    print("limits_qa_success_vs_N.png")


def limits_qa_chain(root, out):
    """Limitations (b): fitted QA success rate (400 us) vs. the maximum chain length of the
    embedding, cell and edge, embeddable instances only (instances that cannot be embedded have
    no chain length). Same logistic fit, style and colours as limits_qa, no bands, no points."""
    import scaling
    ia = pd.read_parquet(root / "results/dataset/instance_arm.parquet",
                         columns=["instance", "arm", "annealing_time_us", "embeddable",
                                  "embedding_max_chain_length", "n_runs", "n_solved", "success_rate"])
    with plt.rc_context(scaling.RC):
        fig, ax = plt.subplots(figsize=(6.4, 6.4))
        for enc, color, mk, name in scaling.ENC:
            r = ia[(ia.arm == f"qa_{enc}") & (ia.annealing_time_us == scaling.QA_T)
                   & ia.embeddable.fillna(False).astype(bool)].copy()
            r["max_chain"] = r.embedding_max_chain_length.astype(float)
            grid, yv, _, par = scaling.fit(r, "max_chain", "success", "success_rate")
            ax.plot(grid, yv, "-", color=color, lw=2.0, zorder=3, label=scaling.stats_label(name, par))
            print(f"limits_qa_success_vs_chain {enc}: n = {par['n']}, "
                  f"McFadden R2 = {par['fit_quality']:.3f}, x50 = {par['x50']:.2f}, "
                  f"rho = {par['spearman_rho']:.4f}, p = {par['spearman_p']:.3g}")
        ax.set_xlim(2, 8)                           # shortest max. chain is 2; both ~0 beyond 7
        ax.set_ylim(0, 1.03)
        ax.grid(alpha=0.3)
        ax.legend(loc="upper right", frameon=True, framealpha=0.9, fontsize=11)
        fig.tight_layout(pad=0.3)
        fig.savefig(out / "limits_qa_success_vs_chain.png", dpi=300)
        plt.close(fig)


# ------------------------------------------ free cells F = mn - 2k (Fig. 5 and Fig. 7 of the paper)
# Same data, fits and bands as results/final_dataset_analysis/RQ1/free_cell (analysis_rq.free_cells_plots):
# points = instances, line = fit over all instances, band = 95 % bootstrap over the instances.
# Paper style: no title, no axis labels (\plotaxes in main.tex), square, fonts as RQ3 (pairs at
# column width), legend with Spearman rho in every panel (Fig. 5 lower right, Fig. 7 upper right);
# the p-values are printed when the figures are made and stated in the text of the paper.
FREE_ENC = (("cell", "#1f77b4", "s", "Cell"), ("edge", "#ff7f0e", "o", "Edge"))   # Fig. 5: cell blue, edge orange
FREE_SOL = (("sa", "#2ca02c", "s", "SA"), ("qa", "#9467bd", "o", "QA"))
SAT_COLOR = "#d62728"      # Fig. 7: SAT reference line (red, free in this figure)
FREE_XMAX = 70           # success panels: right end of the x-axis (only the unsolved 10x10 level lies beyond)
FREE_BOOT = 1000


def _free_data(root, qa_time=400):
    """instance_arm rows of the four arms (QA at qa_time) with free_cells = mn - 2k, all 103 instances."""
    ia = pd.read_parquet(root / "results/dataset/instance_arm.parquet",
                         columns=["instance", "arm", "annealing_time_us", "n_runs", "n_solved",
                                  "success_rate", "tts99_s"])
    inst = pd.read_parquet(root / "results/dataset/instances.parquet", columns=["instance", "free_cells"])
    d = {}
    for arm in ("sa_cell", "sa_edge", "qa_cell", "qa_edge"):
        r = ia[(ia.arm == arm) & ((ia.annealing_time_us == qa_time) if arm.startswith("qa")
                                  else ia.annealing_time_us.isna())].merge(inst, on="instance")
        assert len(r) == 103 and r.instance.is_unique, (arm, len(r))
        d[arm] = r.sort_values("instance").reset_index(drop=True)
    return d


def _free_label(name, sp):
    """Legend label with Spearman rho only; the p-values are given in the text of the paper."""
    return f"{name} ($\\rho$ = {sp['rho']:.2f})".replace("-", "−")


def _free_panel(ax, series, kind, rng):
    """series: (x, y, k, n, colour, marker, name); kind 'logit' (success rate, binomial logistic
    fit over the runs) or 'loglin' (TTS99 of the solved instances, log10 linear in x).
    Returns the legend entries (colour, marker, label with Spearman rho) and the stats per series."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
    from final_experiment.analyze import logit_fit, spearman
    entries, rows = [], []
    for x, y, k, n, col, mk, name in series:
        x, y = np.asarray(x, float), np.asarray(y, float)
        if kind == "loglin":
            ok = np.isfinite(y)
            x, y = x[ok], y[ok]
        else:
            k, n = np.asarray(k, float), np.asarray(n, float)
        jx = x + (rng.uniform(-0.4, 0.4, len(x)) if kind == "logit" else 0)
        ax.plot(jx, y, mk, color=col, ms=9, alpha=0.5, mew=0, zorder=2)   # ~2 pt when printed
        grid = np.linspace(x.min(), x.max(), 300)

        def curve(idx):
            if kind == "logit":
                f = logit_fit(x[idx], k[idx], n[idx])
                return 1 / (1 + np.exp(-(f["intercept"] + f["slope"] * grid)))
            b, a = np.polyfit(x[idx], np.log10(y[idx]), 1)
            return 10 ** (a + b * grid)

        boots = [curve(idx) for idx in (rng.integers(0, len(x), len(x)) for _ in range(FREE_BOOT))
                 if len(set(x[idx])) > 1]
        lo, hi = np.percentile(np.array(boots), [2.5, 97.5], axis=0)
        ax.fill_between(grid, lo, hi, color=col, alpha=0.15, lw=0, zorder=1)
        ax.plot(grid, curve(np.arange(len(x))), "-", color=col, lw=3.0, zorder=3)
        sp = spearman(list(x), list(y))
        entries.append((col, mk, _free_label(name, sp)))
        print(f"  {name}: n = {len(x)}, rho = {sp['rho']:.4f}, p = {sp['p']:.3g}")
        if kind == "logit":     # parameters of the drawn line (fit over all instances)
            f = logit_fit(x, k, n)
            par = {key: f[key] for key in ("intercept", "slope", "x50", "mcfadden_r2", "aic", "converged")}
        else:
            b, a = np.polyfit(x, np.log10(y), 1)
            par = {"intercept": float(a), "slope": float(b)}
        rows.append({"name": name, "n": len(x), "spearman_rho": sp["rho"], "spearman_p": sp["p"],
                     "fit": kind, "fit_params": par, "bootstrap_resamples": len(boots)})
    return entries, rows


def _panel_legend(ax, entries, loc, extra=(), anchor=None):
    """Legend of one panel: marker and line per curve, label with Spearman rho; extra = further handles,
    anchor = bbox_to_anchor in axes coordinates."""
    handles = [plt.Line2D([], [], color=col, marker=mk, lw=2.6, ms=8, label=lab) for col, mk, lab in entries]
    handles += list(extra)
    ax.legend(handles=handles, loc=loc, frameon=True, framealpha=0.85, fontsize=16, handlelength=1.5,
              **({"bbox_to_anchor": anchor} if anchor else {}))


def _free_save(fig, ax, path, **stats):
    ax.grid(alpha=0.3)
    fig.tight_layout(pad=0.3)
    fig.tight_layout(pad=0.3)    # 2nd pass: the larger axes may get wider tick labels
    fig.savefig(path, dpi=300)
    plt.close(fig)
    print(path.name, "x:", ax.get_xlim(), "y:", ax.get_ylim())
    _record(path, ax, **stats)


def rq1_tts_free(root, out):
    """Fig. 5: TTS99 of the solved instances over the free cells F = mn - 2k, cell vs edge, (a) SA (CPU time)
    and (b) QA at 400 us (QPU time); points, log-linear fit, 95 % bootstrap band."""
    d, rng = _free_data(root), np.random.default_rng(11)
    for solver, fname in (("sa", "rq1_tts_free_sa.png"), ("qa", "rq1_tts_free_qa.png")):
        print(fname)
        with plt.rc_context(RQ3_RC):
            fig, ax = plt.subplots(figsize=(6.4, 6.4))
            series = [(d[f"{solver}_{enc}"].free_cells, d[f"{solver}_{enc}"].tts99_s, None, None, col, mk,
                       name) for enc, col, mk, name in FREE_ENC]
            entries, rows = _free_panel(ax, series, "loglin", rng)
            ys = [v for s in series for v in s[1] if v is not None and math.isfinite(v)]
            _log_fit(ax, ys)
            xs = [x for s in series for x, v in zip(s[0], s[1]) if v is not None and math.isfinite(v)]
            ax.set_xlim(min(xs) - 1.5, max(xs) + 1.5)
            _panel_legend(ax, entries, "lower right")
            _free_save(fig, ax, out / fname, series=rows, description=(
                "TTS99 [s] of the solved instances over the free cells F = mn - 2k, "
                + ("SA (CPU time)" if solver == "sa" else "QA at 400 us (QPU time)")
                + "; fit: log10(TTS99) = intercept + slope * F"))


def limits_success_free(root, out):
    """Fig. 7: success rate over the free cells F = mn - 2k, SA vs QA at 400 us (not embeddable = unsolved),
    (a) cell and (b) edge encoding; points (jittered), logistic fit, 95 % bootstrap band; x-axis
    up to FREE_XMAX (fit and rho over all 103 instances). The SAT solver (state of the art) is drawn as a
    horizontal line at its success rate over all instances (1: it solves every instance), below the points."""
    d, rng = _free_data(root), np.random.default_rng(11)
    sat = pd.read_parquet(root / "results/dataset/instances.parquet", columns=["sat_feasible"]).sat_feasible
    sat_rate = float(sat.astype(bool).mean())
    print(f"  SAT: {int(sat.sum())}/{len(sat)} instances solved, success rate {sat_rate}")
    STATS["sat"] = {"instances": len(sat), "solved": int(sat.sum()), "success_rate": sat_rate}
    for enc, fname in (("cell", "limits_success_free_cell.png"), ("edge", "limits_success_free_edge.png")):
        print(fname)
        with plt.rc_context(RQ3_RC):
            fig, ax = plt.subplots(figsize=(6.4, 6.4))
            series = [(d[f"{s}_{enc}"].free_cells, d[f"{s}_{enc}"].success_rate, d[f"{s}_{enc}"].n_solved,
                       d[f"{s}_{enc}"].n_runs, col, mk, name) for s, col, mk, name in FREE_SOL]
            entries, rows = _free_panel(ax, series, "logit", rng)
            ax.axhline(sat_rate, color=SAT_COLOR, ls="--", lw=2.0, zorder=1)   # below points and fits
            ax.set_xlim(min(series[0][0]) - 2, FREE_XMAX)
            ax.set_ylim(-0.03, 1.03)                    # scale ends at 1.0 (margin only for the points at 1)
            _panel_legend(ax, entries, "upper right",
                          extra=[plt.Line2D([], [], color=SAT_COLOR, ls="--", lw=2.0, label="SAT")],
                          anchor=(1.0, 0.955))           # top of the legend just below the SAT line at 1
            _free_save(fig, ax, out / fname, series=rows, sat_line=sat_rate, description=(
                f"success rate over the free cells F = mn - 2k, {enc} encoding, SA vs QA at 400 us "
                "(not embeddable = unsolved); fit: success = 1 / (1 + exp(-(intercept + slope * F))) "
                "over the runs; dashed line: SAT success rate"))


def _stats_md(fname, d):
    """Markdown block of one figure: description, folder and axes, one table (series or curves)."""
    md = [f"### `{fname}`", ""]
    if "description" in d:
        md += [d["description"][0].upper() + d["description"][1:] + ".", ""]
    line = f"Folder `{d['dir']}`"
    if "x_range" in d:
        (x0, x1), (y0, y1) = d["x_range"], d["y_range"]
        line += f"; x [{x0:.4g}, {x1:.4g}], y [{y0:.4g}, {y1:.4g}] ({d['y_scale']})"
    md += [line + ".", ""]
    if "series" in d:
        md += ["| Series | n | Spearman rho | p | p < 0.05 | Fit | Parameters |", "|---|---|---|---|---|---|---|"]
        for s in d["series"]:
            par = s["fit_params"]
            ptxt = f"intercept = {par['intercept']:.4g}, slope = {par['slope']:.4g}"
            if s["fit"] == "logit":
                ptxt += f", x50 = {par['x50']:.4g}, McFadden R2 = {par['mcfadden_r2']:.3f}"
            md.append(f"| {s['name']} | {s['n']} | {s['spearman_rho']:.4f} | {s['spearman_p']:.3g} | "
                      f"{'yes' if s['spearman_p'] < 0.05 else 'no'} | "
                      f"{'logistic' if s['fit'] == 'logit' else 'log-linear'} | {ptxt} |")
    else:
        head, key = ("Curve", "curves") if "curves" in d else ("Legend entry", "entries")
        md += [f"| {head} |", "|---|"] + [f"| {c} |" for c in d[key]]
    return md + [""]


def text_claims(root, qa_time=400):
    """Values stated in the running text of the paper that no figure shows: SAT run time, instances
    solved by QA but not by SA, and per arm the largest solved grid, the largest solved F and the
    largest solved QUBO (QA at qa_time, not embeddable = unsolved), plus the largest embeddable grid."""
    inst = pd.read_parquet(root / "results/dataset/instances.parquet",
                           columns=["instance", "width", "height", "free_cells", "sat_wall_s"])
    ia = pd.read_parquet(root / "results/dataset/instance_arm.parquet",
                         columns=["instance", "arm", "annealing_time_us", "n_solved", "embeddable",
                                  "qubo_after_variables"])
    is_sa = ia.arm.str.startswith("sa_")
    ia = ia[(is_sa & ia.annealing_time_us.isna()) | (~is_sa & (ia.annealing_time_us == qa_time))]
    ia = ia.merge(inst, on="instance").assign(cells=lambda x: x.width * x.height)
    c = {"sat_wall_ms_mean": float(inst.sat_wall_s.mean() * 1e3),
         "sat_wall_ms_median": float(inst.sat_wall_s.median() * 1e3), "arms": {}}
    solved = {a: set(g.instance[g.n_solved > 0]) for a, g in ia.groupby("arm")}
    for enc in ("cell", "edge"):
        c[f"solved_by_qa_not_by_sa_{enc}"] = sorted(solved[f"qa_{enc}"] - solved[f"sa_{enc}"])
    for arm, g in ia.groupby("arm"):
        s = g[g.n_solved > 0].sort_values(["cells", "instance"])
        e = {"solved_instances": len(s), "largest_solved_instance": s.instance.iloc[-1],
             "largest_solved_grid": f"{int(s.width.iloc[-1])}x{int(s.height.iloc[-1])}",
             "max_solved_side": int(np.maximum(s.width, s.height).max()),
             "max_solved_free_cells": int(s.free_cells.max()),
             "max_solved_qubo_variables": int(s.qubo_after_variables.max())}
        if not arm.startswith("sa_"):
            m = g[g.embeddable.fillna(False).astype(bool)].sort_values(["cells", "instance"])
            e["largest_embeddable_grid"] = f"{int(m.width.iloc[-1])}x{int(m.height.iloc[-1])}"
        c["arms"][arm] = e
    STATS["text_claims"] = c


def write_stats(out):
    """<out>/stats.json (all values) and <out>/stats.md (one table per figure)."""
    (out / "stats.json").write_text(json.dumps(STATS, indent=2) + "\n", encoding="utf-8")
    sat, figs = STATS["sat"], STATS["figures"]
    md = ["# Paper figures: statistics", "",
          "Written by `experiments/dataset/paper_figures.py` from the final dataset in `results/dataset/` "
          "(doi:10.5281/zenodo.24539620); all values in full precision in `stats.json`.",
          f"Spearman rho and p over all instances of a series; fits over all instances; bands: 95 % "
          f"bootstrap over the instances ({FREE_BOOT} resamples, seed 11).",
          f"SAT (dashed line in `limits_success_free_*`): {sat['solved']}/{sat['instances']} instances "
          f"solved, success rate {sat['success_rate']}.", "", "## Paper figures (this folder)", ""]
    paper = [f for f in figs if figs[f]["dir"] == out.as_posix()]
    for f in paper:
        md += _stats_md(f, figs[f])
    md += ["## Staged plots (not in the paper)", ""]
    for f in figs:
        if f not in paper:
            md += _stats_md(f, figs[f])
    if "text_claims" in STATS:
        tc = STATS["text_claims"]
        md += ["## Values in the running text of the paper", "",
               f"SAT run time per instance: mean {tc['sat_wall_ms_mean']:.3f} ms, median "
               f"{tc['sat_wall_ms_median']:.3f} ms.", "",
               "Instances solved by QA but not by SA: cell "
               f"{len(tc['solved_by_qa_not_by_sa_cell'])}, edge {len(tc['solved_by_qa_not_by_sa_edge'])}.",
               "", "| Arm | solved instances | largest solved grid (instance) | largest solved F | "
               "largest solved QUBO (variables) | largest embeddable grid |", "|---|---|---|---|---|---|"]
        for arm, e in tc["arms"].items():
            md.append(f"| {arm} | {e['solved_instances']} | {e['largest_solved_grid']} "
                      f"({e['largest_solved_instance']}) | {e['max_solved_free_cells']} | "
                      f"{e['max_solved_qubo_variables']} | {e.get('largest_embeddable_grid', '–')} |")
        md.append("")
    (out / "stats.md").write_text("\n".join(md), encoding="utf-8")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else root / "results/final_dataset_analysis/paper_figures"
    out.mkdir(parents=True, exist_ok=True)
    rq1_tts_free(root, out)            # Fig. 5 (replaces rq1_tts)
    rq3_cegar(root, out, root / "results/final_dataset_analysis/plots_staged")
    rq3_cycles_unsolved(root, out)
    rq3_legend(out)
    limits_success_free(root, out)     # Fig. 7 (replaces limits_qa and limits_qa_chain)
    text_claims(root)                  # values in the running text without a figure
    write_stats(out)
